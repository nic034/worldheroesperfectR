#!/usr/bin/env python3
"""Run accelerated Time Over win cases for the 19 current fighters.

Each MAME session selects two fighters with controller inputs, then accelerates
the opponent's life and timer after 120 consecutive combat frames. This tests
native timer expiry and result routing, not natural play or complete campaigns.
"""

import argparse
import concurrent.futures
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from zipfile import ZipFile


SCRIPTS = Path(__file__).resolve().parent
PROFILES = {'aes:unibios40': ('aes', 'unibios40'), 'neogeo:euro': ('neogeo', 'euro')}
FIGHTERS = tuple(range(1, 20))
SIDES = (1, 2)
MODES = ('normal', 'dm')
OUTCOMES = ('timeout_win',)
FULL_TIMEOUT_WIN = len(PROFILES) * len(FIGHTERS) * len(SIDES) * len(MODES)
RELEASE_PROGRAM = ('c883ff8a8e0a0e1b09b658ebcc1339e668376731',
                   'd242ef038acb29d8e8612ccccdeb686529bf95e2')
RESULT = re.compile(
    r'MATRIX_RESULT fighter=(\d+) target=(\d+) side=(\d+) mode=(normal|dm) '
    r'outcome=(timeout_win) rounds=(\d+)/(\d+) fight_frames=(\d+) '
    r'post=(true|false) result=(\d+) phase=(\d+) players=(\d+) reason=(\S+) status=(PASS|FAIL)')
SELECT = re.compile(r'MATRIX_SELECT frame=(\d+) slot=(\d+) fighter=(\d+)')
FIGHT = re.compile(r'MATRIX_FIGHT frame=(\d+) c1=(\d+) c2=(\d+) mode=(\d+) bank=(\d+) stage=([0-9a-f]{2})')
ROUND = re.compile(r'MATRIX_ROUND_RESULT frame=(\d+) round=(\d+) loser=(\d+) result=(\d+)')
FIXTURE = re.compile(r'MATRIX_FIXTURE frame=(\d+) round=(\d+) type=(\w+) victim=(\d+)')
NEXT = re.compile(r'MATRIX_NEXT_ROUND frame=(\d+) round=(\d+)')
TIMER_ZERO = re.compile(r'MATRIX_TIMER_ZERO frame=(\d+) round=(\d+)')
CAUSE = re.compile(r'MATRIX_TIMEOUT_CAUSE frame=(\d+) round=(\d+) timer=(\d+) victim_life=([0-9a-f]{2})')


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_json(path, value):
    temporary = path.with_suffix(path.suffix + '.part')
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    temporary.replace(path)


def task_name(task):
    profile, fighter, side, mode, outcome = task
    system = PROFILES[profile][0]
    return f'{system}-f{fighter:02d}-p{side}-{mode}-{outcome}'


def markers(lines, prefix, pattern):
    found = [line.strip() for line in lines if line.startswith(prefix)]
    parsed = [pattern.fullmatch(line) for line in found]
    return parsed if all(parsed) else None


def validate_log(task, lines, returncode):
    profile, fighter, side, mode, outcome = task
    errors = []
    if returncode != 0:
        errors.append(f'MAME return code {returncode}')
    if any('[LUA ERROR]' in line or 'Fatal error:' in line for line in lines):
        errors.append('MAME or Lua error')
    if any(line.startswith('MATRIX_ERROR ') for line in lines):
        errors.append('fixture-reported error')
    target = 1 if fighter == 16 else 16
    wanted = 2 if mode == 'normal' else 1
    loser = 3-side
    selections = markers(lines, 'MATRIX_SELECT ', SELECT)
    expected_ids = (fighter, target) if side == 1 else (target, fighter)
    if selections is None or len(selections) != 2 or sorted((int(m[2]), int(m[3])) for m in selections) != [
            (1, expected_ids[0]), (2, expected_ids[1])]:
        errors.append('fighter/side selection evidence absent or contradictory')
    fights = markers(lines, 'MATRIX_FIGHT ', FIGHT)
    if fights is None or len(fights) != 1:
        errors.append('fight entry missing or duplicated')
    else:
        fight = fights[0]
        stage = int(fight[6], 16)
        if ((int(fight[2]), int(fight[3]), int(fight[4]), int(fight[5])) != (
                *expected_ids, 1 if mode == 'dm' else 0, 2 if mode == 'dm' else 0)
                or (mode == 'dm' and stage != 0x1c)
                or (mode == 'normal' and not 0 <= stage < 0x15)):
            errors.append('wrong selected fighters, game mode, program bank or arena')
    fixtures = markers(lines, 'MATRIX_FIXTURE ', FIXTURE)
    if fixtures is None or len(fixtures) != wanted or any(
            int(m[2]) != i or m[3] != outcome or int(m[4]) != loser
            for i, m in enumerate(fixtures, 1)):
        errors.append('fixture sequence missing or contradictory')
    zeros = markers(lines, 'MATRIX_TIMER_ZERO ', TIMER_ZERO)
    if zeros is None or len(zeros) != wanted or any(
            int(m[2]) != i for i, m in enumerate(zeros, 1)):
        errors.append('native timer-zero evidence missing or contradictory')
    causes = markers(lines, 'MATRIX_TIMEOUT_CAUSE ', CAUSE)
    if causes is None or len(causes) != wanted or any(
            int(m[2]) != i or int(m[3]) != 0 or int(m[4], 16) in (0, 0xff)
            for i, m in enumerate(causes, 1)):
        errors.append('non-KO timer-expiry evidence missing or contradictory')
    rounds = markers(lines, 'MATRIX_ROUND_RESULT ', ROUND)
    if rounds is None or len(rounds) != wanted or any(
            int(m[2]) != i or int(m[3]) != loser or int(m[4]) != 3
            for i, m in enumerate(rounds, 1)):
        errors.append('native result/loser sequence missing or contradictory')
    next_rounds = markers(lines, 'MATRIX_NEXT_ROUND ', NEXT)
    if next_rounds is None or len(next_rounds) != wanted-1 or any(
            int(m[2]) != i+1 for i, m in enumerate(next_rounds, 1)):
        errors.append('normal round restart missing or contradictory')
    if (fixtures is not None and zeros is not None and causes is not None and rounds is not None and
            len(fixtures) == len(zeros) == len(causes) == len(rounds) == wanted):
        for i in range(wanted):
            if not (int(fixtures[i][1]) <= int(zeros[i][1]) <= int(causes[i][1]) == int(rounds[i][1])):
                errors.append(f'round {i+1} fixture/timer/result order contradictory')
        if next_rounds and wanted == 2 and not (
                int(rounds[0][1]) < int(next_rounds[0][1]) < int(fixtures[1][1])):
            errors.append('second-round entry order contradictory')
    results = markers(lines, 'MATRIX_RESULT ', RESULT)
    if results is None or len(results) != 1:
        errors.append('final result marker missing or duplicated')
        observed = None
    else:
        m = results[0]
        observed = dict(fighter=int(m[1]), target=int(m[2]), side=int(m[3]), mode=m[4],
                        outcome=m[5], rounds=int(m[6]), required_rounds=int(m[7]),
                        fight_frames=int(m[8]), post=m[9] == 'true', result=int(m[10]),
                        phase=int(m[11]), players=int(m[12]), reason=m[13], fixture_status=m[14])
        if (observed['fighter'], observed['target'], observed['side'], observed['mode'], observed['outcome']) != (
                fighter, target, side, mode, outcome):
            errors.append('final marker describes another cell')
        if (observed['rounds'], observed['required_rounds']) != (wanted, wanted):
            errors.append('incomplete round count')
        if observed['fight_frames'] < 120*wanted or not observed['post']:
            errors.append('insufficient active combat or post-result coverage')
        expected_final = (7, 3, side) if mode == 'normal' else (5, 2, 3)
        if (observed['result'], observed['phase'], observed['players']) != expected_final:
            errors.append('final winner/result/phase state contradictory')
        if observed['reason'] != 'complete' or observed['fixture_status'] != 'PASS':
            errors.append('fixture did not complete successfully')
    return errors, observed


def run_one(task, *, output, mame, rom, bios, timeout):
    profile, fighter, side, mode, outcome = task
    system, bios_name = PROFILES[profile]
    directory = output / task_name(task)
    directory.mkdir()
    env = {key: value for key, value in os.environ.items() if not key.startswith('WHPR_')
           and key not in ('DRIVE_SCRIPT', 'OUT', 'GAME', 'S', 'T', 'D', 'DM')}
    env.update(DRIVE_SCRIPT=str(SCRIPTS/'timeout_win.lua'), WHPR_MATRIX_FIGHTER=str(fighter),
               WHPR_MATRIX_SIDE=str(side), WHPR_MATRIX_MODE=mode, WHPR_MATRIX_OUTCOME=outcome)
    command = [mame, system, '-bios', bios_name, *(['-cart'] if system == 'aes' else []), 'whpdm',
               '-hashpath', str(rom), '-rompath', f'{rom};{bios}', '-noreadconfig', '-noautosave',
               '-skip_gameinfo', '-video', 'none', '-sound', 'none', '-nothrottle', '-seconds_to_run', '125',
               '-autoboot_script', str(SCRIPTS/'drive.lua')]
    started = time.monotonic()
    log = directory/'mame.log'
    try:
        with log.open('wb') as stream:
            run = subprocess.run(command, cwd=directory, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                 timeout=timeout, check=False)
        returncode = run.returncode
        external_error = None
    except (OSError, subprocess.TimeoutExpired) as exc:
        returncode = None
        external_error = repr(exc)
    lines = log.read_text(encoding='utf-8', errors='replace').splitlines() if log.exists() else []
    errors, observed = validate_log(task, lines, returncode)
    if external_error:
        errors.append(external_error)
    case = dict(profile=profile, fighter=fighter, side=side, mode=mode, outcome=outcome,
                target=1 if fighter == 16 else 16, status='PASS' if not errors else 'FAIL',
                errors=errors, observed=observed, mame_returncode=returncode,
                log_sha256=sha(log) if log.exists() else None,
                seconds=round(time.monotonic()-started, 3), path=directory.name)
    atomic_json(directory/'case.json', case)
    return case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rom', required=True, type=Path, help='directory containing whpdm.zip and neogeo.xml')
    parser.add_argument('--bios-dir', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--mame', default='mame')
    parser.add_argument('--profile', action='append', choices=PROFILES)
    parser.add_argument('--fighter', action='append', type=int, choices=FIGHTERS)
    parser.add_argument('--side', action='append', type=int, choices=SIDES)
    parser.add_argument('--mode', action='append', choices=MODES)
    parser.add_argument('--outcome', action='append', choices=OUTCOMES)
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--timeout', type=float, default=90)
    parser.add_argument('--resume', action='store_true', help='reuse strictly verified completed case logs')
    args = parser.parse_args()
    if not 1 <= args.jobs <= 8 or not 0 < args.timeout <= 600:
        parser.error('jobs must be 1..8 and timeout 0..600 seconds')
    rom, bios, output = (path.expanduser().resolve() for path in (args.rom, args.bios_dir, args.output))
    mame = shutil.which(args.mame)
    if not mame:
        parser.error(f'MAME not found: {args.mame}')
    mame = str(Path(mame).resolve())
    for path in (rom/'whpdm.zip', rom/'neogeo.xml', bios/'aes.zip', bios/'neogeo.zip'):
        if not path.is_file():
            parser.error(f'required release input missing: {path}')
    with ZipFile(rom/'whpdm.zip') as chips:
        if len(chips.namelist()) != 24 or chips.getinfo('whpr-p1.p1').file_size != 0x200000 or \
                chips.getinfo('whpr-p2.p2').file_size != 0x600000:
            parser.error('expected current compact 24-chip WHPR ROM')
        program = tuple(hashlib.sha1(chips.read(name)).hexdigest()
                        for name in ('whpr-p1.p1','whpr-p2.p2'))
        if program != RELEASE_PROGRAM:
            parser.error('program SHA-1 does not match the pinned final Jack helper kit')
    tasks = list(itertools.product(args.profile or PROFILES, args.fighter or FIGHTERS,
                                   args.side or SIDES, args.mode or MODES, args.outcome or OUTCOMES))
    if len(tasks) != len(set(tasks)):
        parser.error('duplicate matrix cells requested')
    manifest = dict(schema=1, scope='accelerated opponent low-life and timer Time Over WIN; native result, no natural campaign claim',
                    full_timeout_win_cells=FULL_TIMEOUT_WIN, selected_cells=len(tasks),
                    tasks=[list(task) for task in tasks], program_sha1=list(program),
                    rom_zip_sha256=sha(rom/'whpdm.zip'),
                    xml_sha256=sha(rom/'neogeo.xml'), mame_sha256=sha(mame),
                    mame_version=subprocess.check_output([mame, '-version'], text=True, timeout=30).strip(),
                    bios_sha256={profile: sha(bios/(system+'.zip')) for profile,(system, _) in PROFILES.items()},
                    probe_sha256={name: sha(SCRIPTS/name) for name in
                                  ('drive.lua','timeout_win.lua','test_timeout_win.py')})
    cases = []
    if args.resume:
        if not (output/'manifest.json').is_file():
            parser.error('resume requires an existing manifest.json')
        if json.loads((output/'manifest.json').read_text(encoding='utf-8')) != manifest:
            parser.error('resume input/probe hashes or selected tasks differ from the original run')
        for task in tasks:
            directory = output/task_name(task)
            case_file = directory/'case.json'
            if not case_file.is_file():
                if directory.exists():
                    backup = directory.with_name(directory.name+'.interrupted')
                    if backup.exists():
                        parser.error(f'interrupted evidence backup already exists: {backup}')
                    directory.rename(backup)
                continue
            case = json.loads(case_file.read_text(encoding='utf-8'))
            log = directory/'mame.log'
            if (not log.is_file() or case.get('log_sha256') != sha(log) or
                    tuple(case.get(k) for k in ('profile','fighter','side','mode','outcome')) != task):
                parser.error(f'resume evidence changed or malformed: {directory}')
            lines = log.read_text(encoding='utf-8', errors='replace').splitlines()
            errors, observed = validate_log(task, lines, case.get('mame_returncode'))
            if case.get('status') == 'PASS' and (errors or observed != case.get('observed')):
                parser.error(f'resume PASS verdict disagrees with saved MAME log: {directory}')
            cases.append(case)
    else:
        output.mkdir(parents=True, exist_ok=False)
        atomic_json(output/'manifest.json', manifest)
    completed = {tuple(case[k] for k in ('profile','fighter','side','mode','outcome')) for case in cases}
    remaining = [task for task in tasks if task not in completed]
    atomic_json(output/'summary.json', dict(manifest=manifest, completed=len(cases),
                passed=sum(row['status']=='PASS' for row in cases), cases=cases))
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            future_tasks = {pool.submit(run_one, task, output=output, mame=mame, rom=rom,
                                        bios=bios, timeout=args.timeout): task for task in remaining}
            for future in concurrent.futures.as_completed(future_tasks):
                task = future_tasks[future]
                try:
                    case = future.result()
                except Exception as exc:
                    case = dict(profile=task[0], fighter=task[1], side=task[2], mode=task[3],
                                outcome=task[4], status='FAIL', errors=[repr(exc)], path=task_name(task))
                cases.append(case)
                print(f'{task_name(task)}: {case["status"]}', flush=True)
                atomic_json(output/'summary.json', dict(manifest=manifest, completed=len(cases),
                            passed=sum(row['status']=='PASS' for row in cases), cases=cases))
    finally:
        atomic_json(output/'summary.json', dict(manifest=manifest, completed=len(cases),
                    passed=sum(row['status']=='PASS' for row in cases), cases=cases))
    return int(len(cases) != len(tasks) or any(row['status'] != 'PASS' for row in cases))


if __name__ == '__main__':
    raise SystemExit(main())

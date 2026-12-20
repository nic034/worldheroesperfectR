#!/usr/bin/env python3
"""Run ordered native two-player roster-pair entry checks under MAME 0.276.

Each cell covers 180 uninterrupted combat frames and a read-only hardware
trace. It does not claim natural hits, results, full matches or endings.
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
import uuid
from pathlib import Path
from zipfile import ZipFile

from hardware_bench import BASE_COVERAGE, validate_trace, verify_game_media


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parent
PROFILES = {'aes:unibios40': ('aes', 'unibios40'), 'neogeo:euro': ('neogeo', 'euro')}
FIGHTERS = tuple(range(1, 20))
MODES = ('normal', 'dm')
RELEASE_P1 = 'c883ff8a8e0a0e1b09b658ebcc1339e668376731'
RELEASE_P2 = 'd242ef038acb29d8e8612ccccdeb686529bf95e2'
WATCH_FILES = ('pairwise_fights.lua', 'drive.lua', 'hardware_watch.lua', 'hardware_banks.lua',
               'hardware_exceptions.lua', 'hardware_bench.py', 'test_pairwise_fights.py',
               'hardware_vram.lua', 'hardware_inputs.py', 'hardware_assets.py', 'test_modes.py')
SELECT = re.compile(r'PAIR_SELECT frame=(\d+) slot=(\d+) fighter=(\d+)')
FIGHT = re.compile(r'PAIR_FIGHT frame=(\d+) p1=(\d+) p2=(\d+) mode=(normal|dm) stage=([0-9a-f]{2}) bank=(\d+) players=(\d+)')
RESULT = re.compile(r'PAIR_RESULT p1=(\d+) p2=(\d+) mode=(normal|dm) stage=([0-9a-f]{2}) '
                    r'bank=(\d+) first=(\d+) consecutive=(\d+) total=(\d+) frame=(\d+) '
                    r'reason=(\S+) status=(PASS|FAIL)')


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def file_stat(path):
    info = Path(path).stat()
    return dict(device=info.st_dev, inode=info.st_ino, size=info.st_size,
                mtime_ns=info.st_mtime_ns, ctime_ns=info.st_ctime_ns)


def magic(path):
    with Path(path).open('rb') as stream:
        return stream.read(4)


def mame_identity(launcher):
    launcher = Path(launcher)
    if magic(launcher) == b'\x7fELF':
        inner = launcher
    else:
        script = launcher.read_text(encoding='utf-8')
        if ('MAME_LOCAL_ROOT=' not in script or
                'exec "$MAME_LOCAL_ROOT/root/usr/games/mame" "$@"' not in script):
            raise ValueError('unknown MAME wrapper; supply a direct ELF or the bundled launcher')
        inner = launcher.parent/'root/usr/games/mame'
        if magic(inner) != b'\x7fELF':
            raise ValueError('bundled MAME ELF is missing or invalid')
    return dict(launcher_path=str(launcher), launcher_sha256=sha(launcher),
                launcher_stat=file_stat(launcher), inner_path=str(inner.resolve()),
                inner_sha256=sha(inner), inner_stat=file_stat(inner))


def atomic_json(path, value):
    temporary = path.with_suffix(path.suffix + '.part')
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    temporary.replace(path)


def task_name(task):
    profile, p1, p2, mode = task
    return f'{PROFILES[profile][0]}-p1-{p1:02d}-p2-{p2:02d}-{mode}'


def matrix_tasks(args):
    players = args.p1 or FIGHTERS
    opponents = args.p2 or FIGHTERS
    modes = args.mode or MODES
    explicit = args.profile or []
    inverted = getattr(args, 'invert_balanced', False)
    if inverted and explicit:
        raise ValueError('--invert-balanced cannot be combined with --profile')
    tasks = []
    for mode, p1, p2 in itertools.product(modes, players, opponents):
        # Opposite ordered cells remain on the same platform. Across opponents,
        # every fighter is exercised on both platforms and both player sides.
        balanced = tuple(PROFILES)[(p1 + p2 + (mode == 'dm') + inverted) % len(PROFILES)]
        for profile in explicit or (balanced,):
            tasks.append((profile, p1, p2, mode))
    if len(tasks) != len(set(tasks)):
        raise ValueError('duplicate pairwise cells requested')
    return tasks


def tagged(lines, prefix, pattern):
    found = [line.strip() for line in lines if line.startswith(prefix)]
    parsed = [pattern.fullmatch(line) for line in found]
    return parsed if all(parsed) else None


def validate_log(task, lines, returncode):
    profile, p1, p2, mode = task
    errors = []
    if returncode != 0:
        errors.append(f'MAME return code {returncode}')
    if any('[LUA ERROR]' in line or 'Fatal error:' in line or
           'HARDWARE_OBSERVER_ERROR' in line for line in lines):
        errors.append('MAME, Lua or observer error')
    selections = tagged(lines, 'PAIR_SELECT ', SELECT)
    if selections is None or len(selections) != 2 or sorted((int(m[2]), int(m[3])) for m in selections) != [
            (1, p1), (2, p2)]:
        errors.append('native fighter selection evidence absent or contradictory')
    fights = tagged(lines, 'PAIR_FIGHT ', FIGHT)
    if fights is None or len(fights) != 1:
        errors.append('native fight entry absent or duplicated')
        fight = None
    else:
        match = fights[0]
        fight = dict(frame=int(match[1]), p1=int(match[2]), p2=int(match[3]), mode=match[4],
                     stage=int(match[5], 16), bank=int(match[6]), players=int(match[7]))
        if ((fight['p1'], fight['p2'], fight['mode'], fight['bank'], fight['players']) !=
                (p1, p2, mode, 2 if mode == 'dm' else 0, 3) or
                (mode == 'dm' and fight['stage'] != 0x1c) or
                (mode == 'normal' and fight['stage'] >= 0x15)):
            errors.append('wrong IDs, mode, stage, program bank or player count')
    results = tagged(lines, 'PAIR_RESULT ', RESULT)
    if results is None or len(results) != 1:
        errors.append('final result marker absent or duplicated')
        result = None
    else:
        match = results[0]
        result = dict(p1=int(match[1]), p2=int(match[2]), mode=match[3], stage=int(match[4], 16),
                      bank=int(match[5]), first=int(match[6]), consecutive=int(match[7]),
                      total=int(match[8]), frame=int(match[9]), reason=match[10], status=match[11])
        if ((result['p1'], result['p2'], result['mode'], result['stage'], result['bank']) !=
                (p1, p2, mode, fight['stage'] if fight else -1, fight['bank'] if fight else -1) or
                result['first'] != (fight['frame'] if fight else -1) or
                result['consecutive'] < 180 or result['total'] < 180 or
                result['frame'] - result['first'] < 179 or
                result['reason'] != 'complete' or result['status'] != 'PASS'):
            errors.append('180 consecutive native combat frames not demonstrated')
    return errors, dict(fight=fight, result=result)


def validate_hardware(observation, observed):
    """Keep the inherited startup bank alias distinct from pairwise coverage.

    This does not turn the raw hardware-contract FAIL into a hardware PASS.
    Exactly two pre-fight byte writes at the known native PC are tolerated for
    the narrower roster-pair verdict; any changed signature fails the cell.
    """
    if observation is None:
        return ['read-only hardware trace absent'], []
    errors = []
    known = []
    counts = observation['counts']
    if observation['integrity_errors'] or observation['missing_coverage']:
        errors.append('hardware trace integrity or coverage incomplete')
    if (counts.get('cpu_exceptions') != 0 or counts.get('resets') != 0 or
            counts.get('bank_window_mismatches') != 0 or
            counts.get('fixed_window_mismatches') != 0):
        errors.append('CPU exception, reset or ROM window mismatch observed')
    violations = set(observation['violations'])
    extra = violations - {'BANK_BYTE', 'BANK_PORT_ALIAS'}
    if extra:
        errors.append('hardware violations: ' + ', '.join(sorted(extra)))
    if violations & {'BANK_BYTE', 'BANK_PORT_ALIAS'}:
        events = [row for row in observation['events'] if row['code'] in ('BANK_BYTE', 'BANK_PORT_ALIAS')]
        by_code = {code: [row for row in events if row['code'] == code]
                   for code in ('BANK_BYTE', 'BANK_PORT_ALIAS')}
        fight = observed.get('fight') if observed else None
        signature_ok = (fight and violations == {'BANK_BYTE', 'BANK_PORT_ALIAS'} and
                        all(observation['event_counts'].get(code) == 2 and len(by_code[code]) == 2
                            for code in by_code) and
                        all(row['frame'] < fight['frame'] and row.get('phase') == 0 and
                            row.get('dmact') == 0 and row.get('pc') == 0x1c0e4 and
                            row.get('address') == 0x2ffffe and row.get('mask') == 0xff00 and
                            row.get('value') == 0 for row in events) and
                        [row['frame'] for row in by_code['BANK_BYTE']] ==
                        [row['frame'] for row in by_code['BANK_PORT_ALIAS']])
        if signature_ok:
            known = ['BANK_BYTE', 'BANK_PORT_ALIAS']
        else:
            errors.append('bank alias writes differ from the inherited pre-fight signature')
    if observation['status'] not in ('PASS', 'REVIEW', 'FAIL'):
        errors.append('hardware trace status ' + observation['status'])
    elif observation['status'] == 'FAIL' and not known:
        errors.append('unqualified hardware trace FAIL')
    return errors, known


def assets(output, rom, bios, expected_p1, expected_p2, *, resume):
    directory = output / 'assets'
    paths = {name: directory / name for name in ('whpdm.zip', 'aes.zip', 'neogeo.zip',
                                                  'neogeo.xml', 'program.bin')}
    sources = {'whpdm.zip': rom/'whpdm.zip', 'aes.zip': bios/'aes.zip',
               'neogeo.zip': bios/'neogeo.zip', 'neogeo.xml': rom/'neogeo.xml'}
    if not all(path.is_file() for path in sources.values()):
        raise ValueError('required ROM, software-list XML or AES/MVS BIOS ZIP missing')
    with ZipFile(sources['whpdm.zip']) as archive:
        names = archive.namelist()
        if len(names) != 24 or len(set(names)) != 24:
            raise ValueError('expected exactly 24 uniquely named compact WHPR chips')
        chips = [archive.read(name) for name in ('whpr-p1.p1', 'whpr-p2.p2')]
    if tuple(len(chip) for chip in chips) != (0x200000, 0x600000):
        raise ValueError('compact program chip size mismatch')
    program_sha1 = tuple(hashlib.sha1(chip).hexdigest() for chip in chips)
    if program_sha1 != (expected_p1, expected_p2):
        raise ValueError(f'program SHA-1 mismatch: {program_sha1}')
    if not resume:
        directory.mkdir()
        for name, source in sources.items():
            shutil.copyfile(source, paths[name])
        paths['program.bin'].write_bytes(b''.join(chips))
    if not all(path.is_file() for path in paths.values()):
        raise ValueError('staged assets missing')
    hashes = {name: sha(path) for name, path in paths.items()}
    if hashes['whpdm.zip'] != sha(sources['whpdm.zip']) or hashes['neogeo.xml'] != sha(sources['neogeo.xml']):
        raise ValueError('staged game bytes differ from selected ROM')
    if any(hashes[name] != sha(sources[name]) for name in ('aes.zip', 'neogeo.zip')):
        raise ValueError('staged BIOS bytes differ from selected BIOS')
    if hashes['program.bin'] != hashlib.sha256(b''.join(chips)).hexdigest():
        raise ValueError('staged program differs from ZIP')
    verify_game_media({'hashpath': directory, 'zip': paths['whpdm.zip'],
                       'program': paths['program.bin']})
    return paths, hashes, program_sha1


def run_one(task, *, output, mame, paths, timeout, manifest):
    profile, p1, p2, mode = task
    system, bios_name = PROFILES[profile]
    directory = output / task_name(task)
    directory.mkdir()
    mame_pin = manifest['mame_identity']
    if (file_stat(mame_pin['launcher_path']) != mame_pin['launcher_stat'] or
            file_stat(mame_pin['inner_path']) != mame_pin['inner_stat']):
        raise ValueError('MAME launcher or inner ELF changed before execution')
    if any(sha(paths[name]) != expected for name, expected in manifest['assets'].items()):
        raise ValueError('staged assets changed before MAME execution')
    session = uuid.uuid4().hex
    trace = directory/'trace.jsonl'
    log = directory/'mame.log'
    env = {key: value for key, value in os.environ.items() if not key.startswith('WHPR_')
           and key not in ('DRIVE_SCRIPT', 'OUT', 'GAME', 'S', 'T', 'D', 'DM')}
    env.update(DRIVE_SCRIPT=str(SCRIPTS/'pairwise_fights.lua'), WHPR_PAIR_P1=str(p1),
               WHPR_PAIR_P2=str(p2), WHPR_PAIR_MODE=mode, WHPR_HW_TRACE=str(trace),
               WHPR_HW_PROGRAM=str(paths['program.bin']), WHPR_HW_EXCEPTIONS='1',
               WHPR_HW_ARM_FRAME='500', WHPR_HW_SESSION=session,
               WHPR_HW_CASE=task_name(task), WHPR_HW_PROFILE=profile)
    command = [mame, system, '-bios', bios_name, *(['-cart'] if system == 'aes' else []), 'whpdm',
               '-hashpath', str(paths['neogeo.xml'].parent), '-rompath', str(paths['whpdm.zip'].parent),
               '-noreadconfig', '-noautosave', '-skip_gameinfo', '-video', 'none', '-sound', 'none',
               '-nothrottle', '-debug', '-debugger', 'none', '-seconds_to_run', '90',
               '-autoboot_script', str(SCRIPTS/'drive.lua')]
    started = time.monotonic()
    try:
        with log.open('wb') as stream:
            run = subprocess.run(command, cwd=directory, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                 timeout=timeout, check=False)
        returncode, external_error = run.returncode, None
    except (OSError, subprocess.TimeoutExpired) as exc:
        returncode, external_error = None, repr(exc)
    lines = log.read_text(encoding='utf-8', errors='replace').splitlines() if log.exists() else []
    errors, observed = validate_log(task, lines, returncode)
    if external_error:
        errors.append(external_error)
    if any(sha(paths[name]) != expected for name, expected in manifest['assets'].items()):
        errors.append('staged assets changed during MAME execution')
    if (file_stat(mame_pin['launcher_path']) != mame_pin['launcher_stat'] or
            file_stat(mame_pin['inner_path']) != mame_pin['inner_stat']):
        errors.append('MAME launcher or inner ELF changed during execution')
    observation = validate_trace(trace, session=session, case=task_name(task), profile=profile,
                                 required=BASE_COVERAGE, min_frames=180, returncode=returncode,
                                 runtime_error=external_error) if trace.is_file() else None
    hardware_errors, known = validate_hardware(observation, observed)
    errors.extend(hardware_errors)
    case = dict(profile=profile, p1=p1, p2=p2, mode=mode,
                status='PASS' if not errors else 'FAIL', errors=errors, observed=observed,
                hardware=observation, known_hardware_violations=known,
                mame_returncode=returncode, session=session,
                log_sha256=sha(log) if log.is_file() else None,
                trace_sha256=sha(trace) if trace.is_file() else None,
                seconds=round(time.monotonic()-started, 3), path=directory.name,
                asset_sha256=manifest['assets'])
    atomic_json(directory/'case.json', case)
    return case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rom', required=True, type=Path, help='directory with whpdm.zip and neogeo.xml')
    parser.add_argument('--bios-dir', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--mame', default='mame')
    parser.add_argument('--profile', action='append', choices=PROFILES,
                        help='specify one or both profiles; default balances one profile per pair')
    parser.add_argument('--invert-balanced', action='store_true',
                        help='select the opposite profile for each ordered pair/mode')
    parser.add_argument('--p1', action='append', type=int, choices=FIGHTERS)
    parser.add_argument('--p2', action='append', type=int, choices=FIGHTERS)
    parser.add_argument('--mode', action='append', choices=MODES)
    parser.add_argument('--expect-p1-sha1', default=RELEASE_P1,
                        help='pin candidate P1 explicitly when testing a new kit')
    parser.add_argument('--expect-p2-sha1', default=RELEASE_P2,
                        help='pin candidate P2 explicitly when testing a new kit')
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--timeout', type=float, default=120)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    if not 1 <= args.jobs <= 8 or not 0 < args.timeout <= 600:
        parser.error('jobs must be 1..8 and timeout 0..600 seconds')
    rom, bios, output = (path.expanduser().resolve() for path in (args.rom, args.bios_dir, args.output))
    mame = shutil.which(args.mame)
    if not mame:
        parser.error('MAME not found')
    mame = str(Path(mame).resolve())
    try:
        executable = mame_identity(mame)
    except (OSError, UnicodeError, ValueError) as exc:
        parser.error(str(exc))
    try:
        tasks = matrix_tasks(args)
    except ValueError as exc:
        parser.error(str(exc))
    if args.resume and not output.is_dir() or not args.resume and output.exists():
        parser.error('output must exist only with --resume')
    if not args.resume:
        output.mkdir(parents=True)
    try:
        paths, hashes, program_sha1 = assets(output, rom, bios, args.expect_p1_sha1,
                                             args.expect_p2_sha1, resume=args.resume)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    sources = {name: sha(SCRIPTS/name) for name in WATCH_FILES}
    manifest = dict(schema=1, scope='ordered roster pair entry; no result, natural-hit or ending claim',
                    profile_policy='inverted' if args.invert_balanced else 'balanced',
                    tasks=[list(task) for task in tasks], assets=hashes,
                    program_sha1=list(program_sha1), sources=sources,
                    mame_identity=executable,
                    mame_version=subprocess.check_output([mame, '-version'], text=True).strip(),
                    mame_path=mame, rom_path=str(rom), bios_path=str(bios),
                    output_path=str(output), timeout=args.timeout)
    if not manifest['mame_version'].startswith('0.276'):
        parser.error('native exception observer requires MAME 0.276')
    if args.resume:
        if not (output/'manifest.json').is_file():
            parser.error('resume manifest missing')
        if json.loads((output/'manifest.json').read_text(encoding='utf-8')) != manifest:
            parser.error('resume inputs, probes or selected tasks differ from original run')
    else:
        atomic_json(output/'manifest.json', manifest)
    cases = []
    if args.resume:
        for task in tasks:
            directory = output/task_name(task)
            if not (directory/'case.json').is_file():
                if directory.exists():
                    backup = directory.with_name(directory.name+'.interrupted')
                    if backup.exists():
                        parser.error('interrupted evidence backup exists: ' + str(backup))
                    directory.rename(backup)
                continue
            case = json.loads((directory/'case.json').read_text(encoding='utf-8'))
            log, trace = directory/'mame.log', directory/'trace.jsonl'
            if (not log.is_file() or not trace.is_file() or sha(log) != case.get('log_sha256')
                    or sha(trace) != case.get('trace_sha256') or
                    tuple(case.get(k) for k in ('profile', 'p1', 'p2', 'mode')) != task or
                    case.get('asset_sha256') != hashes):
                parser.error('resume evidence changed or malformed: ' + str(directory))
            errors, observed = validate_log(task, log.read_text(errors='replace').splitlines(),
                                            case.get('mame_returncode'))
            hardware = validate_trace(trace, session=case['session'], case=task_name(task),
                                      profile=task[0], required=BASE_COVERAGE, min_frames=180,
                                      returncode=case.get('mame_returncode'))
            hardware_errors, known = validate_hardware(hardware, observed)
            if case['status'] == 'PASS' and (errors or hardware_errors or
                                             observed != case.get('observed') or
                                             hardware != case.get('hardware') or
                                             known != case.get('known_hardware_violations')):
                parser.error('resume PASS disagrees with saved evidence: ' + str(directory))
            cases.append(case)
    completed = {tuple(case[k] for k in ('profile', 'p1', 'p2', 'mode')) for case in cases}
    remaining = [task for task in tasks if task not in completed]
    def summary(runtime_integrity=None):
        value = dict(manifest=manifest, completed=len(cases),
                     passed=sum(row['status']=='PASS' for row in cases), cases=cases)
        if runtime_integrity is not None:
            value['runtime_integrity'] = runtime_integrity
        atomic_json(output/'summary.json', value)
    summary()
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            futures = {pool.submit(run_one, task, output=output, mame=mame, paths=paths,
                                   timeout=args.timeout, manifest=manifest): task for task in remaining}
            for future in concurrent.futures.as_completed(futures):
                task = futures[future]
                try:
                    case = future.result()
                except Exception as exc:
                    case = dict(profile=task[0], p1=task[1], p2=task[2], mode=task[3],
                                status='FAIL', errors=[repr(exc)], path=task_name(task))
                cases.append(case)
                print(f'{task_name(task)}: {case["status"]}', flush=True)
                summary()
    finally:
        summary()
    try:
        final_mame_ok = mame_identity(mame) == executable
    except (OSError, UnicodeError, ValueError):
        final_mame_ok = False
    try:
        final_assets_ok = all(sha(paths[name]) == expected for name, expected in hashes.items())
    except OSError:
        final_assets_ok = False
    summary(runtime_integrity=dict(mame_launcher_and_inner_elf=final_mame_ok,
                                   staged_assets=final_assets_ok))
    if not final_mame_ok:
        print('MAME launcher or inner ELF changed during matrix', flush=True)
    if not final_assets_ok:
        print('Staged ROM, XML, BIOS or program changed during matrix', flush=True)
    return int(len(cases) != len(tasks) or any(row['status'] != 'PASS' for row in cases)
               or not final_mame_ok or not final_assets_ok)


if __name__ == '__main__':
    raise SystemExit(main())

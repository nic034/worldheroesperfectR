#!/usr/bin/env python3
"""Run accelerated consecutive-win Death Match probes on a pinned WHPR set.

This bench rejects a reset or missing next fight. It does not declare a
character ending qualified merely because twelve wins were counted.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = Path(__file__).with_name('campaign_matrix.lua')
DRIVE = Path(__file__).with_name('drive.lua')
EXCEPTIONS = Path(__file__).with_name('hardware_exceptions.lua')
PROFILES = {'aes': ('aes', 'unibios40'), 'mvs': ('neogeo', 'euro')}
RESULT = re.compile(
    r'^WHPR_CAMPAIGN_RESULT (PASS|FAIL|INCOMPLETE) fighter=(\d+) fights=(\d+) '
    r'wins=(\d+) target=(\d+) reason=([a-z_]+) exceptions=(\d+) '
    r'ending_frames=(\d+) game_over_frames=(\d+) bank0_frame=(\d+)$'
)
PHASE = re.compile(
    r'^WHPR_CAMPAIGN_EVENT event=phase frame=(\d+) state=(\d+) bank=(\d+) '
    r'result=(\d+) players=(\d+) stage=([0-9a-f]{2}) streak=(\d+)$'
)
CURRENT_P2_SHA1 = '6d4a61d23c5e6cbf96e8b9f2c03fca9815d2a4ff'
CURRENT_P1_SHA1 = '7254d41c9351beabc21aaf56396b4f44b29f0cd3'
REQUIRED_SHOTS = ('ending-120', 'ending-480', 'ending-5000',
                  'game-over-start', 'game-over-120', 'title-return')


def sha1(data):
    return hashlib.sha1(data).hexdigest()


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_json(path, value):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')
    temporary.replace(path)


def screenshot_hashes(directory):
    return {path.name: sha256_file(path) for path in sorted(directory.glob('*.png'))}


def one_result(lines, fighter, target, bank0_signature):
    markers = [RESULT.fullmatch(line) for line in lines if line.startswith('WHPR_CAMPAIGN_RESULT ')]
    if len(markers) != 1 or markers[0] is None or any('[LUA ERROR]' in line for line in lines):
        return {'status': 'FAIL', 'reason': 'missing_or_ambiguous_result'}
    status, actual_fighter, fights, wins, actual_target, reason, exceptions, ending, over, bank0 = markers[0].groups()
    if int(actual_fighter) != fighter or int(actual_target) != target:
        return {'status': 'FAIL', 'reason': 'wrong_case_result'}
    outcome = {'status': status, 'reason': reason, 'fights': int(fights),
               'wins': int(wins), 'exceptions': int(exceptions),
               'ending_frames': int(ending), 'game_over_frames': int(over),
               'bank0_frame': int(bank0)}
    if status == 'PASS' and reason != 'none':
        outcome.update(status='FAIL', reason='inconsistent_pass_reason')
        return outcome
    if outcome['exceptions'] != 0:
        outcome.update(status='FAIL', reason='native_exception')
        return outcome
    if outcome['fights'] != target or outcome['wins'] != target:
        outcome.update(status='FAIL', reason='incomplete_ladder')
        return outcome
    if status == 'INCOMPLETE' and (reason != 'ending_not_qualified' or target == 12):
        outcome.update(status='FAIL', reason='unexpected_incomplete_reason')
        return outcome
    if target == 12 and status == 'PASS':
        finals = [line for line in lines if line.startswith('WHPR_CAMPAIGN_EVENT event=final_target_win ')]
        if len(finals) != 1 or 'opponent=18 ' not in finals[0]:
            outcome.update(status='FAIL', reason='missing_final_boss')
            return outcome
        phases = []
        for line in lines:
            if line.startswith('WHPR_CAMPAIGN_EVENT event=phase '):
                match = PHASE.fullmatch(line)
                if match is None:
                    outcome.update(status='FAIL', reason='malformed_phase')
                    return outcome
                frame, state, bank, result, players, stage, streak = match.groups()
                phases.append((int(frame), int(state), int(bank), int(players),
                               int(stage, 16), int(streak)))
        final_frame = int(re.search(r'frame=(\d+)', finals[0]).group(1))
        route = []
        for state in (7, 5, 15, 0):
            choices = [p for p in phases if p[0] > final_frame and p[1] == state and
                       p[3] == 0 and p[5] == 12 and
                       (not route or p[0] > route[-1][0])]
            if not choices:
                outcome.update(status='FAIL', reason='postfinal_phase_sequence')
                return outcome
            route.append(choices[0])
        if any('event=native_exception ' in line for line in lines):
            outcome.update(status='FAIL', reason='native_exception')
            return outcome
        if outcome['ending_frames'] < 5000 or outcome['game_over_frames'] < 300 or outcome['bank0_frame'] <= final_frame:
            outcome.update(status='FAIL', reason='ending_duration_or_bank')
            return outcome
        required_events = ('ending_start', 'stage1f_bank0', 'game_over_start',
                           'title_transition', 'title_return')
        event_frames = []
        for tag in required_events:
            hits = [line for line in lines if line.startswith(f'WHPR_CAMPAIGN_EVENT event={tag} ')]
            if len(hits) != 1:
                outcome.update(status='FAIL', reason='missing_or_ambiguous_ending_event')
                return outcome
            if tag == 'stage1f_bank0' and f'mapped={bank0_signature} ' not in hits[0]:
                outcome.update(status='FAIL', reason='mapped_bank0_signature')
                return outcome
            event_frames.append(int(re.search(r'frame=(\d+)', hits[0]).group(1)))
        if event_frames != sorted(event_frames):
            outcome.update(status='FAIL', reason='ending_event_order')
            return outcome
        outcome['postfinal_route'] = [
            {'frame': frame, 'state': state, 'bank': bank, 'stage': stage}
            for frame, state, bank, _, stage, _ in route
        ]
    return outcome


def run_case(args, system, fighter, output):
    machine, bios = PROFILES[system]
    directory = output / f'{system}-fighter-{fighter:02d}'
    directory.mkdir(parents=True, exist_ok=True)
    case_path = directory / 'case-result.json'
    if args.resume and case_path.is_file():
        try:
            previous = json.loads(case_path.read_text())
            log_path = directory / 'mame.log'
            verified = one_result(
                log_path.read_text(encoding='utf-8', errors='replace').splitlines(),
                fighter, args.wins, args.bank0_signature)
            if (previous.get('input_id') == args.input_id and
                previous.get('status') in ('PASS', 'INCOMPLETE') and
                verified.get('status') == previous.get('status') and
                previous.get('mame_log_sha256') == sha256_file(log_path) and
                previous.get('snapshots') == screenshot_hashes(directory)):
                previous['resumed'] = True
                return previous
        except (OSError, ValueError, KeyError):
            pass
    cfg = directory / 'cfg'
    cfg.mkdir(exist_ok=True)
    for path in directory.glob('*.png'):
        path.unlink()
    env = {key: value for key, value in os.environ.items()
           if not key.startswith('WHPR_') and key not in ('DRIVE_SCRIPT', 'OUT', 'GAME', 'CASE')}
    env.update(DRIVE_SCRIPT=str(SCRIPT), WHPR_CAMPAIGN_FIGHTER=str(fighter),
               WHPR_CAMPAIGN_WINS=str(args.wins), WHPR_CAMPAIGN_LIMIT=str(args.limit_frames),
               WHPR_CAMPAIGN_OUT=str(directory),
               WHPR_CAMPAIGN_BANK0_SIGNATURE=args.bank0_signature,
               WHPR_HW_EXCEPTIONS='1', WHPR_HW_ARM_FRAME='500')
    cart = ['-cart', 'whpdm'] if machine == 'aes' else ['whpdm']
    command = [str(args.mame), machine, '-bios', bios, *cart,
               '-hashpath', str(args.hashpath),
               '-rompath', f'{args.hashpath};{args.bios_dir}',
               '-noreadconfig', '-noautosave', '-cfg_directory', str(cfg),
               '-skip_gameinfo', '-video', 'none', '-sound', 'none', '-nothrottle',
               '-debug', '-debugger', 'none',
               '-seconds_to_run', str((args.limit_frames + 59) // 60 + 10),
               '-autoboot_script', str(DRIVE)]
    start = time.monotonic()
    try:
        with (directory / 'mame.log').open('wb') as log:
            completed = subprocess.run(command, cwd=directory, env=env, stdout=log,
                                       stderr=subprocess.STDOUT, timeout=args.timeout)
    except subprocess.TimeoutExpired:
        result = {'profile': system, 'fighter': fighter, 'status': 'FAIL',
                  'reason': 'wall_time_limit', 'seconds': round(time.monotonic() - start, 2),
                  'input_id': args.input_id}
        atomic_json(case_path, result)
        return result
    lines = (directory / 'mame.log').read_text(encoding='utf-8', errors='replace').splitlines()
    parsed = one_result(lines, fighter, args.wins, args.bank0_signature)
    if completed.returncode != 0:
        parsed.update(status='FAIL', reason='mame_exit_' + str(completed.returncode))
    parsed.update(profile=system, fighter=fighter, seconds=round(time.monotonic() - start, 2),
                  events=sum(line.startswith('WHPR_CAMPAIGN_EVENT ') for line in lines),
                  snapshots=screenshot_hashes(directory),
                  mame_log_sha256=sha256_file(directory / 'mame.log'),
                  input_id=args.input_id)
    if args.wins == 12 and parsed['status'] == 'PASS':
        required = list(REQUIRED_SHOTS)
        if parsed['ending_frames'] > 8500:
            required.append('ending-8500')
        for tag in required:
            path = directory / (tag + '.png')
            if not path.is_file():
                parsed.update(status='FAIL', reason='missing_snapshot_' + tag.replace('-', '_'))
                break
            try:
                with Image.open(path) as source:
                    rgb = source.convert('RGB')
                    colors = len(rgb.getcolors(rgb.width * rgb.height) or [])
                    if rgb.size != (320, 224) or colors < 2:
                        parsed.update(status='FAIL', reason='blank_snapshot_' + tag.replace('-', '_'))
                        break
            except Exception:
                parsed.update(status='FAIL', reason='invalid_snapshot_' + tag.replace('-', '_'))
                break
    atomic_json(case_path, parsed)
    return parsed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mame', type=Path, required=True)
    parser.add_argument('--hashpath', type=Path, required=True)
    parser.add_argument('--bios-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--profile', action='append', choices=PROFILES, required=True)
    parser.add_argument('--fighter', action='append', type=int, choices=range(1, 20))
    parser.add_argument('--all-fighters', action='store_true')
    parser.add_argument('--jobs', type=int, default=1)
    parser.add_argument('--resume', action='store_true',
                        help='reuse hash-matched complete cells in an identical manifest')
    parser.add_argument('--wins', type=int, default=12, choices=range(2, 13))
    parser.add_argument('--limit-frames', type=int, default=60000)
    parser.add_argument('--timeout', type=int, default=360)
    parser.add_argument('--expected-p2-sha1', default=CURRENT_P2_SHA1)
    parser.add_argument('--expected-p1-sha1', default=CURRENT_P1_SHA1)
    args = parser.parse_args()
    args.mame, args.hashpath = args.mame.resolve(), args.hashpath.resolve()
    args.bios_dir, args.output = args.bios_dir.resolve(), args.output.resolve()
    if args.limit_frames < 3000 or args.timeout < 30 or args.jobs < 1 or args.jobs > 3:
        parser.error('invalid jobs or time limits')
    fighters = sorted(set((args.fighter or []) + (list(range(1, 20)) if args.all_fighters else [])))
    if not fighters:
        parser.error('select --fighter or --all-fighters')
    with ZipFile(args.hashpath / 'whpdm.zip') as archive:
        p1_bytes = archive.read('whpr-p1.p1')
        p1 = sha1(p1_bytes)
        p2 = sha1(archive.read('whpr-p2.p2'))
    at = 0x100000 + 0xf7a40
    args.bank0_signature = ':'.join(
        f'{int.from_bytes(p1_bytes[at+i:at+i+2], "little"):04x}'
        for i in range(0, 8, 2))
    if len(p1_bytes) != 0x200000:
        parser.error('unexpected P1 size')
    if p1 != args.expected_p1_sha1:
        parser.error(f'P1 SHA-1 mismatch: {p1}')
    if p2 != args.expected_p2_sha1:
        parser.error(f'P2 SHA-1 mismatch: {p2}')
    mame_elf = args.mame.parent / 'root/usr/games/mame'
    inputs = [args.mame, mame_elf, args.hashpath / 'whpdm.zip', args.hashpath / 'neogeo.xml',
              args.bios_dir / 'aes.zip', args.bios_dir / 'neogeo.zip', SCRIPT, DRIVE,
              EXCEPTIONS, Path(__file__)]
    for path in inputs:
        if not path.is_file():
            parser.error(f'missing input: {path}')
    fingerprints = {str(path): sha256_file(path) for path in inputs}
    args.output.mkdir(parents=True, exist_ok=True)
    cases = [(system, fighter) for system in args.profile for fighter in fighters]
    manifest = {'schema': 1, 'p1_sha1': p1, 'p2_sha1': p2,
                'bank0_signature': args.bank0_signature,
                'fingerprints': fingerprints, 'wins': args.wins,
                'limit_frames': args.limit_frames, 'timeout': args.timeout,
                'cases': [f'{system}-fighter-{fighter:02d}' for system, fighter in cases]}
    args.input_id = hashlib.sha256(
        json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    manifest['input_id'] = args.input_id
    manifest_path = args.output / 'manifest.json'
    if manifest_path.exists():
        if json.loads(manifest_path.read_text()) != manifest:
            parser.error('output manifest differs from pinned inputs or case matrix')
    elif args.resume and any(args.output.iterdir()):
        parser.error('cannot resume an output directory without a manifest')
    else:
        atomic_json(manifest_path, manifest)
    runs = []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        pending = {pool.submit(run_case, args, system, fighter, args.output): (system, fighter)
                   for system, fighter in cases}
        for future in as_completed(pending):
            result = future.result()
            runs.append(result)
            print(result['profile'], result['fighter'], result['status'], result['reason'], flush=True)
    runs.sort(key=lambda result: (result['profile'], result['fighter']))
    report = {'p1_sha1': p1, 'p2_sha1': p2, 'fingerprints': fingerprints,
              'bank0_signature': args.bank0_signature,
              'rompath': [str(args.hashpath), str(args.bios_dir)],
              'wins_required': args.wins, 'runs': runs,
              'status': ('FAIL' if any(r['status'] == 'FAIL' for r in runs) else
                         'PASS' if all(r['status'] == 'PASS' for r in runs) else 'INCOMPLETE')}
    atomic_json(args.output / 'campaign-results.json', report)
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())

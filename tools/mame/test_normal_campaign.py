#!/usr/bin/env python3
"""MAME Normal Game ladder/ending bench with pinned ROM and native exceptions.

The script advances KOs in RAM after 120 live frames. It qualifies campaign
routing and ending playback, not natural combat or sound output.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
from zipfile import ZipFile

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
LUA = Path(__file__).with_name('normal_campaign.lua')
DRIVE = LUA.with_name('drive.lua')
EXCEPTIONS = LUA.with_name('hardware_exceptions.lua')
PROFILES = {'aes': ('aes', 'unibios40'), 'mvs': ('neogeo', 'euro')}
SHOT_TAGS = ('ending-120', 'ending-480', 'ending-5000',
             'game-over-start', 'game-over-120', 'title-return')
OPTIONAL_SHOTS = ('ending-8500',)
RESULT = re.compile(
    r'^WHPR_NORMAL_RESULT (PASS|FAIL) fighter=(\d+) rounds=(\d+) '
    r'results=(\d+) opponents=(\d+) ending_frames=(\d+) '
    r'game_over_frames=(\d+) exception_count=(\d+) reason=([a-z_]+)$'
)
EVENT = re.compile(r'^WHPR_NORMAL_EVENT event=([a-z_]+) frame=(\d+)(?: (.*))?$')
CURRENT_ZIP_SHA256 = '7d42838ccca0e4aa8eae13090bb42e44bc122bb4c8596d9785ce7b6498cf4893'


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


def fingerprints(args):
    kit_zip = args.kit_dir / 'whpdm.zip'
    xml = args.kit_dir / 'neogeo.xml'
    mame_elf = args.mame.parent / 'root/usr/games/mame'
    bios = {name: args.bios_dir / name for name in ('aes.zip', 'neogeo.zip')}
    required = [kit_zip, xml, args.mame, mame_elf, LUA, DRIVE, EXCEPTIONS,
                Path(__file__), *bios.values()]
    for path in required:
        if not path.is_file():
            raise ValueError(f'missing input: {path}')
    pins = {'kit_zip_sha256': sha256_file(kit_zip), 'xml_sha256': sha256_file(xml),
            'mame_sha256': sha256_file(args.mame),
            'mame_elf_sha256': sha256_file(mame_elf),
            'lua_sha256': sha256_file(LUA),
            'drive_sha256': sha256_file(DRIVE),
            'runner_sha256': sha256_file(Path(__file__)),
            'exception_observer_sha256': sha256_file(EXCEPTIONS),
            'bios_sha256': {name: sha256_file(path) for name, path in bios.items()}}
    if pins['kit_zip_sha256'] != args.expected_kit_sha256:
        raise ValueError('kit ZIP hash mismatch: ' + pins['kit_zip_sha256'])
    with ZipFile(kit_zip) as archive:
        pins['rom_members_sha256'] = {
            name: hashlib.sha256(archive.read(name)).hexdigest()
            for name in sorted(archive.namelist())
        }
    if len(pins['rom_members_sha256']) != 24 or not {'whpr-p1.p1', 'whpr-p2.p2'} <= pins['rom_members_sha256'].keys():
        raise ValueError('unexpected WHPR ROM ZIP members')
    return pins


def validate_case(log_lines, directory, fighter):
    markers = [RESULT.fullmatch(line) for line in log_lines
               if line.startswith('WHPR_NORMAL_RESULT ')]
    if len(markers) != 1 or markers[0] is None or any(
        '[LUA ERROR]' in line or 'HARDWARE_OBSERVER_ERROR' in line for line in log_lines
    ):
        return {'status': 'FAIL', 'reason': 'missing_or_ambiguous_result'}
    status, actual, rounds, results, opponents, ending, over, exceptions, reason = markers[0].groups()
    result = {'status': status, 'reason': reason, 'rounds': int(rounds),
              'results': int(results), 'opponents': int(opponents),
              'ending_frames': int(ending), 'game_over_frames': int(over),
              'exception_count': int(exceptions)}
    if int(actual) != fighter or status != 'PASS' or reason != 'none':
        result.update(status='FAIL', reason='lua_verdict')
        return result
    if (int(rounds), int(results), int(opponents), int(exceptions)) != (23, 23, 10, 0):
        result.update(status='FAIL', reason='counts')
        return result
    events = []
    for line in log_lines:
        if line.startswith('WHPR_NORMAL_EVENT '):
            marker = EVENT.fullmatch(line)
            if marker is None:
                result.update(status='FAIL', reason='malformed_event')
                return result
            events.append((marker.group(1), int(marker.group(2)), marker.group(3) or ''))
    phases = ('final_boss_win', 'ending_start', 'game_over_start',
              'title_transition', 'title_return')
    position = []
    for phase in phases:
        hits = [frame for tag, frame, _ in events if tag == phase]
        if len(hits) != 1:
            result.update(status='FAIL', reason='missing_or_ambiguous_phase')
            return result
        position.append(hits[0])
    if position != sorted(position) or len(set(position)) != len(position):
        result.update(status='FAIL', reason='phase_order')
        return result
    if len([1 for tag, _, _ in events if tag == 'round_win']) != 23:
        result.update(status='FAIL', reason='round_events')
        return result
    if any(tag in ('cpu_exception', 'observer_error') for tag, _, _ in events):
        result.update(status='FAIL', reason='native_exception')
        return result
    images = {}
    if int(ending) > 8500 and not (directory / 'ending-8500.png').is_file():
        result.update(status='FAIL', reason='missing_snapshot_ending_8500')
        return result
    for tag in SHOT_TAGS + OPTIONAL_SHOTS:
        path = directory / (tag + '.png')
        if not path.is_file():
            if tag in SHOT_TAGS:
                result.update(status='FAIL', reason='missing_snapshot_' + tag.replace('-', '_'))
                return result
            continue
        try:
            with Image.open(path) as source:
                pixels = source.convert('RGB')
                size = pixels.size
                colors = len(pixels.getcolors(pixels.width * pixels.height) or [])
        except Exception:
            result.update(status='FAIL', reason='invalid_snapshot_' + tag.replace('-', '_'))
            return result
        if size != (320, 224) or colors < 2:
            result.update(status='FAIL', reason='blank_snapshot_' + tag.replace('-', '_'))
            return result
        images[tag] = {'sha256': sha256_file(path), 'size': list(size), 'colors': colors}
    result.update(phases=dict(zip(phases, position)), snapshots=images)
    return result


def run_case(args, system, fighter):
    machine, bios = PROFILES[system]
    directory = args.output / f'{system}-fighter-{fighter:02d}'
    directory.mkdir(parents=True, exist_ok=True)
    case_path = directory / 'case-result.json'
    if args.resume and case_path.is_file():
        try:
            previous = json.loads(case_path.read_text())
            log_path = directory / 'mame.log'
            verified = validate_case(
                log_path.read_text(encoding='utf-8', errors='replace').splitlines(),
                directory, fighter)
            if (previous.get('input_id') == args.input_id and
                previous.get('status') == 'PASS' and verified.get('status') == 'PASS' and
                previous.get('mame_log_sha256') == sha256_file(log_path) and
                previous.get('snapshots') == verified.get('snapshots')):
                previous['resumed'] = True
                return previous
        except (OSError, ValueError, KeyError):
            pass
    cfg = directory / 'cfg'
    cfg.mkdir(exist_ok=True)
    for tag in SHOT_TAGS + OPTIONAL_SHOTS:
        (directory / (tag + '.png')).unlink(missing_ok=True)
    env = {key: value for key, value in os.environ.items()
           if not key.startswith('WHPR_') and key not in ('DRIVE_SCRIPT', 'OUT', 'GAME', 'CASE')}
    env.update(DRIVE_SCRIPT=str(LUA), WHPR_NORMAL_FIGHTER=str(fighter),
               WHPR_NORMAL_LIMIT=str(args.limit_frames), WHPR_NORMAL_OUT=str(directory),
               WHPR_HW_EXCEPTIONS='1', WHPR_HW_ARM_FRAME='500')
    cart = ['-cart', 'whpdm'] if machine == 'aes' else ['whpdm']
    cmd = [str(args.mame), machine, '-bios', bios, *cart,
           '-hashpath', str(args.kit_dir),
           '-rompath', f'{args.kit_dir};{args.bios_dir}',
           '-noreadconfig', '-noautosave', '-cfg_directory', str(cfg),
           '-skip_gameinfo', '-video', 'none', '-sound', 'none', '-nothrottle',
           '-debug', '-debugger', 'none',
           '-seconds_to_run', str((args.limit_frames + 59) // 60 + 10),
           '-autoboot_script', str(DRIVE)]
    start = time.monotonic()
    log_path = directory / 'mame.log'
    try:
        with log_path.open('wb') as log:
            completed = subprocess.run(cmd, cwd=directory, env=env, stdout=log,
                                       stderr=subprocess.STDOUT, timeout=args.timeout)
    except subprocess.TimeoutExpired:
        result = {'profile': system, 'fighter': fighter, 'status': 'FAIL',
                  'reason': 'wall_time_limit', 'wall_seconds': round(time.monotonic() - start, 2),
                  'input_id': args.input_id}
        atomic_json(case_path, result)
        return result
    lines = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
    result = validate_case(lines, directory, fighter)
    if completed.returncode != 0:
        result.update(status='FAIL', reason=f'mame_exit_{completed.returncode}')
    result.update(profile=system, fighter=fighter,
                  wall_seconds=round(time.monotonic() - start, 2),
                  mame_log_sha256=sha256_file(log_path), input_id=args.input_id)
    atomic_json(case_path, result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mame', type=Path, required=True)
    parser.add_argument('--kit-dir', type=Path, required=True)
    parser.add_argument('--bios-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--profile', action='append', choices=PROFILES, required=True)
    parser.add_argument('--fighter', action='append', type=int, choices=range(1, 20))
    parser.add_argument('--all-fighters', action='store_true')
    parser.add_argument('--resume', action='store_true',
                        help='reuse only hash-matched PASS cells in an identical manifest')
    parser.add_argument('--jobs', type=int, default=1)
    parser.add_argument('--limit-frames', type=int, default=60000)
    parser.add_argument('--timeout', type=int, default=240)
    parser.add_argument('--expected-kit-sha256', default=CURRENT_ZIP_SHA256)
    args = parser.parse_args()
    args.mame, args.kit_dir = args.mame.resolve(), args.kit_dir.resolve()
    args.bios_dir, args.output = args.bios_dir.resolve(), args.output.resolve()
    if args.jobs < 1 or args.jobs > 3 or args.limit_frames < 45000 or args.timeout < 30:
        parser.error('invalid jobs or time limits')
    fighters = sorted(set((args.fighter or []) + (list(range(1, 20)) if args.all_fighters else [])))
    if not fighters:
        parser.error('select --fighter or --all-fighters')
    try:
        pins = fingerprints(args)
    except ValueError as exc:
        parser.error(str(exc))
    args.output.mkdir(parents=True, exist_ok=True)
    cases = [(system, fighter) for system in args.profile for fighter in fighters]
    manifest = {'schema': 1, 'pins': pins, 'profiles': args.profile, 'fighters': fighters,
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
        pending = {pool.submit(run_case, args, system, fighter): (system, fighter)
                   for system, fighter in cases}
        for future in as_completed(pending):
            result = future.result()
            runs.append(result)
            print(result['profile'], result['fighter'], result['status'],
                  result['reason'], result.get('wall_seconds'), flush=True)
    runs.sort(key=lambda result: (result['profile'], result['fighter']))
    report = {'schema': 1, 'scope': 'accelerated Normal Game ending and route; silent video',
              'rom_source': str(args.kit_dir / 'whpdm.zip'),
              'rompath': [str(args.kit_dir), str(args.bios_dir)],
              'hashpath': str(args.kit_dir), 'pins': pins,
              'profiles': args.profile, 'fighters': fighters, 'jobs': args.jobs,
              'runs': runs, 'status': 'PASS' if all(r['status'] == 'PASS' for r in runs) else 'FAIL'}
    atomic_json(args.output / 'normal-campaign-results.json', report)
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())

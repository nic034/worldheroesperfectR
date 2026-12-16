#!/usr/bin/env python3
"""Verify native jump direction in Standard and Turbo through a real versus fight."""

import argparse
import csv
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
import re
import subprocess

from hardware_bench import SCRIPTS, environment, execute


def signed(word):
    return ((word + 0x8000) & 0xffff) - 0x8000


def read_jump(rows, delay_events):
    first = rows[0]
    result = {key: first[key] for key in ('trial', 'repeat', 'direction', 'pattern', 'facing', 'hold')}
    direction = first['direction']
    want = 0 if direction == 'up' else 1 if (direction == 'forward') == (first['facing'] == 'right') else -1
    pattern = first['pattern']
    y0 = signed(int(first['y']) - int(first['other_y']))
    x0 = signed(int(first['x']) - int(first['other_x']))
    heights = [abs(signed(int(row['y']) - int(row['other_y']) - y0)) for row in rows]
    delta = [signed(int(row['x']) - int(row['other_x']) - x0) for row in rows]
    launch = next((i for i, h in enumerate(heights) if h >= 0x80), None)
    apex = max(range(len(rows)), key=heights.__getitem__)
    onset = next((i for i, row in enumerate(rows) if row['phase'] == 'held'), None)
    expected_state_before = {'direct': (4,5), 'horizontal-first': (9,10), 'walk': (9,10), 'dash': (12,13)}
    before_state = int(rows[onset-1]['state']) if onset is not None and onset > 0 else None
    delay_init = [event for event in delay_events if int(event['pc']) == 0x2d2ae]
    direction_bits = 15 ^ int(first['mask'])
    sampled = [row for row in rows if row['phase'] == 'held']
    game_matches = sum((int(row['input']) & 15) == direction_bits for row in sampled)
    launch_delta = delta[apex] - delta[launch-1] if launch is not None and launch > 0 else delta[apex]
    result.update(
        state_before_diagonal=before_state, hold_start=onset, airborne_dx=launch_delta,
        game_input_matches=game_matches,
        delay_init_writes=len(delay_init), delay_init_nonzero=sum(int(event['new']) != 0 for event in delay_init),
        launch_frame=launch, max_height=heights[apex], apex_dx=delta[apex],
        delay_max=max(int(row['delay']) for row in rows),
        delay_at_press=[int(row['delay']) for row in rows[:int(first['hold'])+3]],
        control_bus_reads=sum(int(row['reads']) for row in rows),
        control_bus_matches=sum(int(row['matched']) for row in rows),
        input_bytes=[int(row['input']) for row in rows[:int(first['hold'])+3]],
        launch_state=int(rows[launch]['state']) if launch is not None else None,
    )
    errors = []
    if len(rows) < 70 or [int(row['t']) for row in rows] != list(range(len(rows))):
        errors.append('incomplete or noncontiguous jump trace')
    if not result['control_bus_matches'] or not game_matches:
        errors.append('direction was not sampled on the controller bus and latched by the game')
    if (signed(int(first['other_x'])-int(first['x'])) > 0) != (first['facing'] == 'right'):
        errors.append('fighter and opponent were not on the required sides at the start')
    if not result['delay_init_writes']:
        errors.append('native direction timer initialization was not observed')
    # A dash may have native input lockout; up-first already chose a vertical
    # jump before its diagonal component arrives. Report these as behavioral
    # measurements, rather than incorrectly requiring a cancellation.
    if pattern in expected_state_before and before_state not in expected_state_before[pattern]:
        errors.append(f'expected {pattern} lead state, got {before_state}')
    if result['delay_init_nonzero']:
        errors.append('native direction timer initialization wrote a nonzero byte')
    if (launch is None or heights[apex] < 0x400) and pattern != 'dash':
        errors.append('no actual jump')
    elif launch is not None:
        if want == 0 and abs(launch_delta) > 0x200:
            errors.append('neutral jump drifted horizontally')
        if pattern in ('direct', 'horizontal-first', 'walk', 'dash') and want != 0 and want*launch_delta < 0x300:
            errors.append('diagonal jump failed to travel in commanded direction')
        if pattern == 'up-first' and before_state == 16 and (result['launch_state'] != 16 or abs(launch_delta) > 0x200):
            errors.append('jump selected by the first Up changed after a later horizontal input')
        if heights[-1] > 0x100:
            errors.append('fighter did not land during sampling window')
    if any(row['life'] != first['life'] or row['other_life'] != first['other_life'] for row in rows):
        errors.append('combat interrupted the jump (damage)')
    result['outcome'] = ('airborne' if launch is not None and heights[apex] >= 0x400 else
                         'dash-lockout-observation' if pattern == 'dash' else 'no-jump')
    result['status'] = 'FAIL' if errors else 'PASS'
    result['errors'] = errors
    return result


def read_run(path, speed, repeats, patterns):
    with path.open(newline='', encoding='ascii') as stream:
        rows = list(csv.DictReader(stream))
    expected_speed = 0 if speed == 'standard' else 0xa5
    if not rows or any(int(row['speed']) != expected_speed for row in rows):
        raise ValueError('fight was not consistently in the selected speed')
    groups = {}
    for row in rows:
        groups.setdefault(int(row['trial']), []).append(row)
    with (path.parent/'delay-events.csv').open(newline='', encoding='ascii') as stream:
        events = list(csv.DictReader(stream))
    trials = [read_jump(group, [event for event in events if int(event['trial']) == index])
              for index, group in groups.items()]
    identities = [(int(trial['repeat']), trial['pattern'], trial['direction']) for trial in trials]
    expected = [(rep, pattern, direction) for rep in range(1, repeats+1)
                for pattern in ('direct','horizontal-first','up-first','walk','dash') if pattern in patterns
                for direction in (('up','back','forward') if pattern == 'direct' else ('back','forward'))]
    if identities != expected:
        raise ValueError(f'coverage mismatch: {identities!r}')
    return trials


def replay(args, job):
    profile, mode, stage, side, facing, speed, fighter = job
    system, bios = profile.split(':', 1)
    name = f'{system}-{mode}-{stage}-{speed}-char{fighter}-p{side}-{facing}'
    result = dict(profile=profile, mode=mode, stage=stage, side=side, facing=facing, speed=speed, fighter=fighter)
    env = environment(dict(
        DRIVE_SCRIPT=SCRIPTS/'jump_direction.lua', WHPR_STYLE='jump-direction', WHPR_MODE=mode, STAGE=stage,
        WHPR_CHAR=fighter, WHPR_TARGET=2 if fighter != 2 else 1, WHPR_SIDE=side,
        WHPR_NATIVE_TURBO='p1' if speed == 'turbo' else 'normal', WHPR_JUMP_FACING=facing,
        WHPR_JUMP_REPEATS=args.repeats, WHPR_JUMP_PATTERNS=','.join(args.pattern), WHPR_FRAMES=args.frames, REF='0',
    ))
    cmd = [args.mame, system, '-bios', bios, *(['-cart'] if system == 'aes' else []), 'whpdm',
           '-rompath', f'{args.rom};{args.bios_dir}', '-hashpath', str(args.rom), '-noreadconfig', '-noautosave',
           '-skip_gameinfo', '-video', 'none', '-sound', 'none', '-nothrottle', '-autoboot_delay', '0',
           '-autoboot_script', str(SCRIPTS/'drive.lua'), '-seconds_to_run', str(115+args.frames//55)]
    for attempt in (0, 60, 120):
        path = args.output / f'{name}-{attempt}'
        path.mkdir()
        try:
            code, error, log = execute(cmd, path, dict(env, OUT=str(path), WHPR_BOOT_OFFSET=str(attempt)), args.timeout)
            if not re.search(r'^FIGHT\s+', log, re.M):
                continue
            if code != 0 or error:
                raise ValueError(error or f'MAME exited with {code}')
            marker = re.search(r'^JUMP_RESULT trials=(\d+)/(\d+) menus=(\d+) speed=([0-9a-f]{2}) reason=(\S+)$', log, re.M)
            count = args.repeats*(3*('direct' in args.pattern) + 2*(len(args.pattern)-('direct' in args.pattern)))
            if not marker or marker.groups() != (str(count), str(count), '1',
                                                'a5' if speed == 'turbo' else '00', 'complete'):
                return dict(result, status='INCOMPLETE', log=path.name,
                            error=f'incomplete real-fight coverage: {marker[0] if marker else "missing completion marker"}')
            fight_window = re.search(r'^FIGHT_WINDOW mode=(\d+) stage=([0-9a-f]{2}) bank=(\d+)$', log, re.M)
            if not fight_window or fight_window[1] != ('1' if mode == 'dm' else '0') or (mode == 'dm' and fight_window[2] != stage):
                return dict(result, status='INCOMPLETE', error='wrong game mode or arena', log=path.name)
            trials = read_run(path/'jumps.csv', speed, args.repeats, args.pattern)
            status = 'FAIL' if any(trial['status'] != 'PASS' for trial in trials) else 'PASS'
            return dict(result, status=status, attempt=attempt, log=path.name, trials=trials)
        except (OSError, ValueError, EOFError, KeyError) as exc:
            return dict(result, status='FAIL', error=str(exc), log=path.name)
    return dict(result, status='INCOMPLETE', error='fight did not start in three boot attempts')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('rom', 'bios-dir', 'output'):
        parser.add_argument(f'--{option}', type=lambda value: Path(value).resolve(), required=True)
    parser.add_argument('--mame', default='mame')
    parser.add_argument('--profile', action='append', choices=('aes:unibios40', 'neogeo:euro'))
    parser.add_argument('--mode', action='append', choices=('normal', 'dm'))
    parser.add_argument('--stage', default='17')
    parser.add_argument('--side', action='append', type=int, choices=(1, 2))
    parser.add_argument('--facing', action='append', choices=('left', 'right'))
    parser.add_argument('--speed', action='append', choices=('standard', 'turbo'))
    parser.add_argument('--fighter', action='append', type=int, choices=range(1, 20))
    parser.add_argument('--pattern', action='append', choices=('direct','horizontal-first','up-first','walk','dash'))
    parser.add_argument('--repeats', type=int, default=2)
    parser.add_argument('--frames', type=int, default=3400)
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--timeout', type=float, default=140)
    args = parser.parse_args()
    args.pattern = sorted(set(args.pattern or ['direct']))
    if not 1 <= args.repeats <= 5 or not 600 <= args.frames <= 4000 or not 1 <= args.jobs <= 8:
        parser.error('expected 1–5 repeats, 600–4000 fight frames and 1–8 jobs')
    if not all((args.rom / name).is_file() for name in ('whpdm.zip', 'neogeo.xml')) or not args.bios_dir.is_dir():
        parser.error('supply patched whpdm.zip, neogeo.xml and a BIOS folder')
    mame_version = subprocess.check_output([args.mame, '-version'], timeout=30, text=True).strip()
    args.output.mkdir(parents=True, exist_ok=False)
    jobs = [(profile, mode, args.stage if mode == 'dm' else '00', side, facing, speed, fighter)
            for profile, mode, side, facing, speed, fighter in product(
                args.profile or ['neogeo:euro'], args.mode or ['normal'], args.side or [1, 2],
                args.facing or ['left', 'right'], args.speed or ['standard', 'turbo'], args.fighter or [2])]
    report = dict(mame_version=mame_version, patterns=args.pattern, repeats=args.repeats, rom_sha256=hashlib.sha256((args.rom/'whpdm.zip').read_bytes()).hexdigest(), results=[])
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for result in pool.map(lambda job: replay(args, job), jobs):
            report['results'].append(result)
            trials = result.get('trials', [])
            details = result.get('error', '') or ', '.join(f"{t['pattern']}/{t['direction']}={t['status']}(dx={t['apex_dx']},dy={t['max_height']},delay={t['delay_max']})" for t in trials)
            print(f"{result['status']} {result['profile']} {result['mode']}/{result['stage']} {result['speed']} "
                  f"char{result['fighter']} P{result['side']} {result['facing']} {details}", flush=True)
    # Same native action and direction must produce the same launch outcome in
    # Standard and Turbo. In particular, a native dash that does not cancel is
    # reported separately rather than being mistaken for a successful jump.
    pairs = {}
    for result in report['results']:
        key = tuple(result[k] for k in ('profile','mode','stage','side','facing','fighter'))
        pairs.setdefault(key, {})[result['speed']] = result
    mismatches = []
    for key, pair in pairs.items():
        if set(pair) != {'standard','turbo'} or any('trials' not in row for row in pair.values()):
            continue
        for left, right in zip(pair['standard']['trials'], pair['turbo']['trials']):
            if (left['outcome'], left['launch_state']) != (right['outcome'], right['launch_state']):
                mismatches.append(dict(profile=key, pattern=left['pattern'], direction=left['direction'],
                                       standard=left['outcome'], turbo=right['outcome']))
    report['speed_outcome_mismatches'] = mismatches
    (args.output/'results.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    return int(bool(mismatches) or any(row['status'] != 'PASS' for row in report['results']))


if __name__ == '__main__':
    raise SystemExit(main())

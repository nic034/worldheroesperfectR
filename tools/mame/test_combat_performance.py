#!/usr/bin/env python3
"""Measure Neo Geo game updates against video frames in repeatable MAME fights."""

import argparse
import csv
import hashlib
import json
import math
import re
import subprocess
import wave
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
from statistics import median
from typing import NamedTuple

from cadence_phases import analyze as analyze_phases
from hardware_bench import SCRIPTS, environment, execute
from test_modes import COMPACT_STAGE_BANKS


class Move(NamedTuple):
    fighter: int
    name: str
    inputs: str
    state: int
    attack: int = 0


# Directions use numpad notation with the fighter facing right.
QCF_A = '2:4 3:4 6A:5'
QCF_C = '2:4 3:4 6C:5'
CHARGE_A = '4:70 6A:5'
CHARGE_C = '4:70 6C:5'
CASES = {
    'dragon': Move(1, 'Leaping Foot Slice', QCF_C, 0x108),
    'hanzou': Move(2, 'Dragon Wave', QCF_A, 0x100),
    'muscle-power': Move(3, 'Muscle Bomber', CHARGE_C, 0x100),
    'j-carn': Move(4, 'Charged punch', CHARGE_A, 0x100),
    'janne': Move(5, 'Aura Bird', CHARGE_A, 0x100),
    'rasputin': Move(6, 'Fireball', QCF_A, 0x100),
    'fuuma': Move(7, 'Cyclone Slash', QCF_A, 0x100),
    'brocken': Move(8, 'Rocket Punch', QCF_A, 0x100),
    'shura': Move(9, 'Tiger Fang', CHARGE_A, 0x100),
    'ryoko': Move(10, 'Bosatsu Sho', '2:4 1:4 4A:5', 0x100),
    'kidd-ship': Move(11, 'Pirate Ship Blast', QCF_A, 0x10c),
    'mudman': Move(12, 'Mud Attack', QCF_A, 0x100),
    'erick': Move(13, 'Long Horn', CHARGE_A, 0x10c),
    'j-maximum': Move(14, 'Shoulder Butt Crash', QCF_C, 0x100),
    'jack': Move(15, 'Mixer Crush', QCF_A, 0x100),
    'ryofu': Move(16, 'Sou Ran Bu', QCF_A, 0x10c),
    'zeus': Move(17, 'Megaton Punch', QCF_A, 0x100),
    'neo-dio': Move(18, 'Ground Saver', QCF_C, 0x104),
    'gokuu': Move(19, 'Rising Kick', '6:4 2:4 3C:5', 0x100),
    'kidd-knuckle': Move(11, 'Shark Knuckle', CHARGE_A, 0x100),
    'kidd-spiral': Move(11, 'Spiral Kick', CHARGE_C, 0x108),
    'kidd-upper': Move(11, 'Shark Upper', '2:70 8A:5', 0x104),
    'kidd-hyper': Move(11, 'Hyper Dash Kick', '6:4 3:4 2:4 1:4 4C:5', 0x110),
    'kidd-shark': Move(11, 'Aerial Shark Kick', '9:5 3CD:5', 0x8e, 0x0516),
}
PROFILES = ('aes:unibios40', 'neogeo:euro')
VIDEO_RATE = 6_000_000 / (384 * 264)


def read_run(path, move, mode, stage, frames):
    with path.open(newline='', encoding='ascii') as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) < frames * 0.8:
        raise ValueError(f'only {len(rows)} active video frames captured')
    frames_by_segment = {}
    for row in rows:
        group = frames_by_segment.setdefault(int(row['segment']), [])
        group.append(int(row['frame']))
        if mode == 'dm' and (row['stage'] != stage or
                             int(row['bank']) != COMPACT_STAGE_BANKS[f'stage_{stage}']):
            raise ValueError('unexpected Death Match stage or bank')
        if mode == 'normal' and row['bank'] != '0':
            raise ValueError('NORMAL should use the unbanked stage program')
    for group in frames_by_segment.values():
        if group != list(range(group[0], group[-1] + 1)):
            raise ValueError('video frame trace contains a gap or duplicate')
    special_frames = [row for row in rows if int(row['state'], 16) == move.state
                      and (not move.attack or int(row['move'], 16) == move.attack)]
    if not special_frames:
        raise ValueError(f'{move.name} never reached state {move.state:#x}')
    ticks = [int(row['updates']) for row in rows]
    if any(value < 0 or value > 2 for value in ticks):
        raise ValueError('invalid native combat update count')
    offsets = sorted(int(row['update_offset_cycles']) for row in rows if int(row['updates']) == 1)
    if not offsets or offsets[0] < 0:
        raise ValueError('missing combat-update timing')
    return {
        'frames': len(rows), 'updates': sum(ticks), 'zero_update_frames': ticks.count(0),
        'double_update_frames': ticks.count(2), 'average_updates_per_second': round(VIDEO_RATE * sum(ticks) / len(rows), 3),
        'special_frames': len(special_frames), 'special_states': sorted({row['state'] for row in special_frames}),
        'frames_without_video_irq_ack': sum(int(row['video_irqs']) == 0 for row in rows),
        'misses_in_vblank_wait': sum(row['updates'] == '0' and row['interrupted_pc'] in ('eaca', 'eace')
                                     for row in rows),
        'hitstop_frames': sum(int(row['hitstop']) > 0 or int(row['opponent_hitstop']) > 0 for row in rows),
        'zero_update_special_frames': sum(int(row['updates']) == 0 for row in special_frames),
        'median_update_offset_cycles': int(median(offsets)),
        'p95_update_offset_cycles': offsets[math.ceil(0.95 * len(offsets)) - 1],
        'max_update_offset_cycles': offsets[-1],
        'late_pc': [row['interrupted_pc'] for row in rows if int(row['updates']) == 0],
    }


def read_satellite_audio(path):
    with path.open(newline='', encoding='ascii') as stream:
        rows = list(csv.DictReader(stream))
    bus = {kind: [(float(row['time']), int(row['value'], 16)) for row in rows if row['event'] == kind]
           for kind in ('send', 'latch', 'reply')}
    sent = [value for _, value in bus['send']]
    if not any(sent[i:i + 3] == [0xfc, 0x04, 0x50] for i in range(len(sent))):
        raise ValueError('Satellite Beam music command was not sent')
    if any([value for _, value in bus[kind]] != sent for kind in ('latch', 'reply')):
        raise ValueError('68000 sound writes differ from Z80 latch reads or replies')
    reply_delays = [reply - send for (send, _), (reply, _) in zip(bus['send'], bus['reply'])]
    if any(not send <= latch <= reply for (send, _), (latch, _), (reply, _) in
           zip(bus['send'], bus['latch'], bus['reply'])):
        raise ValueError('Satellite Beam sound bus events are out of order')

    effects = {0xaa: (0x383d, 0x3855), 0xa3: (0x67ba, 0x67c3)}
    decoded = {cue: 0 for cue in effects}
    starts = {cue: [] for cue in effects}
    registers = {}
    cue, time = None, 0.0
    for row in rows:
        value = int(row['value'], 16)
        when = float(row['time'])
        if row['event'] == 'dispatch':
            cue, time = value, when
            if cue in decoded:
                decoded[cue] += 1
        elif row['event'] == 'adpcm_a':
            register = int(row['register'], 16)
            registers[register] = value
            if register != 0 or value & 0x80 or cue not in effects or not 0 <= when - time <= 0.002:
                continue
            for channel in range(6):
                if not value & (1 << channel):
                    continue
                sample = tuple(registers.get(base + 8 + channel, -256) * 256 +
                               registers.get(base + channel, -1) for base in (0x10, 0x20))
                if sample == effects[cue]:
                    starts[cue].append((int(row['frame']), when, channel + 1))
    for cue in effects:
        if decoded[cue] < 2 or len(starts[cue]) < 2:
            raise ValueError(f'Satellite Beam replay did not exercise sample {cue:02x}')
    if len(starts[0xaa]) != decoded[0xaa]:
        raise ValueError('Satellite Beam lost an AA sample start after the Z80 decoded it')
    return {
        'commands': len(sent),
        'longest_reply_us': round(max(reply_delays) * 1_000_000, 1),
        'effects': {
            f'{cue:02x}': {
                'decoded': decoded[cue], 'key_ons': len(starts[cue]),
                'channels': sorted({channel for _, _, channel in starts[cue]}),
                'key_on_times': [
                    {'frame': frame, 'seconds_from_reset': when, 'channel': channel}
                    for frame, when, channel in starts[cue]
                ],
            } for cue in effects
        },
    }


def packed_palette_count(log):
    """Require one unambiguous report from the actual VRAM observer."""
    lines = [line for line in log.splitlines() if line.startswith('RASTER_PALETTE ')]
    if len(lines) != 1 or lines[0] != 'RASTER_PALETTE reserved_attr_writes=0':
        raise ValueError('missing, duplicate or nonzero reserved palette observation')
    return 0


def replay(args, job):
    case, profile, mode, stage, side = job
    move = CASES[case]
    system, bios = profile.split(':', 1)
    name = f'{system}-{mode}-{stage}-{case}-p{side}'
    result = dict(case=case, fighter=move.fighter, move=move.name, profile=profile, mode=mode, stage=stage, side=side)
    inputs = move.inputs
    if args.native_turbo:
        movement = '6:10 4:8'
        if args.native_turbo_dashes:
            movement += ' 5:18 6:2 5:2 6:12 5:26 4:2 5:2 4:12 5:32'
        inputs = f'{movement} {inputs}'
    env = environment(dict(
        DRIVE_SCRIPT=SCRIPTS/'combat_performance.lua', WHPR_STYLE='cadence', WHPR_MODE=mode, STAGE=stage,
        WHPR_CHAR=move.fighter, WHPR_TARGET=move.fighter if args.mirror else 16, WHPR_SIDE=side,
        WHPR_PERF_MIRROR=int(args.mirror), WHPR_PERF_DEFENSE=args.defense,
        WHPR_SATELLITE_AUDIO=int(args.satellite_audio),
        WHPR_PERF_PHASES=int(args.phase_trace), WHPR_PERF_RASTER=int(args.raster), WHPR_PACKED_PALETTES=int(args.packed_palettes),
        WHPR_TURBO_MOVEMENT=int(args.turbo_movement),
        WHPR_NATIVE_TURBO=args.native_turbo or '',
        WHPR_FRAMES=args.frames, WHPR_PERF_SEQUENCE=inputs,
        WHPR_PERF_PERIOD=max(80, 48+sum(int(token.split(':')[1]) for token in inputs.split())), REF='0',
    ))
    if args.native_turbo:
        env['WHPR_TURBO_NATIVE_PC'] = f"{args.turbo_symbols['turbo_native_step']:x}"
        env['WHPR_TURBO_SCALED_PC'] = f"{args.turbo_symbols['turbo_scaled_step']:x}"
        if 'turbo_recovery' in args.turbo_symbols:
            env['WHPR_TURBO_RECOVERY_PC'] = f"{args.turbo_symbols['turbo_recovery_store']:x}"
            env['WHPR_TURBO_RECOVERY_SCALED_PC'] = f"{args.turbo_symbols['turbo_recovery_scaled']:x}"
    cmd = [args.mame, system, '-bios', bios, *(['-cart'] if system == 'aes' else []), 'whpdm',
           '-rompath', f'{args.rom};{args.bios_dir}', '-hashpath', str(args.rom), '-noreadconfig', '-noautosave',
           '-skip_gameinfo', '-video', 'none', '-sound', 'none', '-nothrottle', '-autoboot_delay', '0',
           '-autoboot_script', str(SCRIPTS/'drive.lua'), '-seconds_to_run', str(115+args.frames//55)]
    for attempt in (0, 60, 120):
        path = args.output / f'{name}-{attempt}'
        path.mkdir()
        command = [*cmd, '-wavwrite', str(path / 'satellite-audio.wav')] if args.satellite_wav else cmd
        try:
            code, error, log = execute(command, path, dict(env, OUT=str(path), WHPR_BOOT_OFFSET=str(attempt)), args.timeout)
            fight = re.search(r'^FIGHT\s+', log, re.M)
            if not fight and "Attempted to map non-existent port 'IN5'" in log:
                continue
            if code != 0 or error:
                raise ValueError(error or f'MAME exited with {code}')
            if not fight:
                continue
            if not re.search(r'^LOOP_RESULT\s+', log, re.M):
                raise ValueError('fight did not reach the sampling deadline')
            result.update(read_run(path / 'cadence.csv', move, mode, stage, args.frames))
            if args.phase_trace:
                result['phases'] = analyze_phases(path / 'cadence.csv', path / 'cadence-phases.csv')
            if args.native_turbo:
                marker = re.search(
                    r'^TURBO_NATIVE flag=([0-9a-f]{2}) standard=(\d+),(\d+) scaled=(\d+),(\d+) errors=(\d+)$',
                    log, re.M)
                menu = re.search(
                    r'^TURBO_MENU opened=(\d+) labels=(\d+) restored=(\d+) writes=(\d+) mode_select=(\d+)$',
                    log, re.M)
                expected = args.native_turbo in ('p1', 'p2')
                scales = expected and (mode != 'dm' or stage != '15')
                timing_candidate = 'turbo_recovery' in args.turbo_symbols
                if not marker or marker[1] != ('a5' if expected else '00') or int(marker[6]):
                    raise ValueError(f'native Turbo movement check failed: {marker[0] if marker else "missing trace"}')
                walking = list(map(int, (marker[4], marker[5])))
                walking_coverage = walking if scales else list(map(int, (marker[2], marker[3])))
                # Hanzou's forward and retreat route is the walking regression test.
                if (not scales and any(walking)) or (case == 'hanzou' and not all(walking_coverage)):
                    raise ValueError(f'native Turbo walking coverage failed: {marker[0]}')
                labels = {'normal': 3, 'p1': 2, 'p2': 3, 'timeout': 1}[args.native_turbo]
                writes = {'normal': 80, 'p1': 60, 'p2': 60, 'timeout': 40}[args.native_turbo]
                if not menu or tuple(map(int, menu.groups())) != (1, labels, 1, writes, 1):
                    raise ValueError('speed menu did not render and restore both FIX rows before MODE SELECT')
                if args.native_turbo == 'timeout' and 'TURBO_TIMEOUT count=1' not in log.splitlines():
                    raise ValueError('speed panel did not time out once to Standard')
                result['native_turbo_steps'] = walking
                if args.native_turbo_dashes:
                    dash = re.search(r'^TURBO_DASH native=(\d+),(\d+) scaled=(\d+),(\d+)$', log, re.M)
                    if not dash:
                        raise ValueError('missing dash displacement trace')
                    native_dash, scaled_dash = list(map(int, dash.groups()[:2])), list(map(int, dash.groups()[2:]))
                    if (not scales and any(scaled_dash)) or not (scaled_dash if scales else native_dash)[side - 1]:
                        raise ValueError(f'dash displacement coverage failed: {dash[0]}')
                    result['native_turbo_dashes'] = scaled_dash
                if timing_candidate:
                    recovery = re.search(r'^TURBO_RECOVERY scaled=(\d+),(\d+)$', log, re.M)
                    if not recovery:
                        raise ValueError('missing native recovery trace')
                    counts = list(map(int, recovery.groups()))
                    tuned = case in ('hanzou', 'kidd-knuckle', 'kidd-upper')
                    if ((not expected or not tuned) and any(counts)) or (expected and tuned and not counts[side - 1]):
                        raise ValueError('native recovery changes did not match the selected speed and move')
                    result['native_turbo_recovery'] = counts
            if args.turbo_movement:
                movement = re.search(r'^TURBO_WALK forward=(\d+) backward=(\d+)$', log, re.M)
                if not movement or not any(map(int, movement.groups())):
                    raise ValueError('no eligible Turbo walking displacement in this replay')
                result['turbo_walk_steps'] = dict(forward=int(movement[1]), backward=int(movement[2]))
            if args.raster:
                details = re.search(
                    r'^RASTER samples=(\d+) skipped=(\d+) error_gt2=\d+ max_px=(\d+) bad_frames_gt8=(\d+)'
                    r' a6_ne_108000=\d+ outside_table=\d+ outside_table_writes=(\d+)$', log, re.M)
                coverage = re.search(r'^RASTER_COVERAGE measured_frames=(\d+) ', log, re.M)
                if (not details or not coverage or int(coverage[1]) < result['frames'] * 0.8
                        or f'RASTER_RESULT PASS stage={stage} reset=0' not in log):
                    raise ValueError('incomplete raster trace or invalid VRAM resume')
                keys = ('samples', 'skipped', 'max_px', 'bad_frames_gt8', 'outside_table_writes')
                result['raster'] = dict(zip(keys, map(int, details.groups())), measured_frames=int(coverage[1]))
                if args.packed_palettes:
                    result['raster']['reserved_palette_writes'] = packed_palette_count(log)
                if result['raster']['outside_table_writes']:
                    raise ValueError('floor IRQ wrote a value sourced outside its table')
            if args.satellite_audio:
                result['satellite_audio'] = read_satellite_audio(path / 'satellite-audio.csv')
                beam = result['satellite_audio']['effects']['a3']
                if args.satellite_all_beam_starts and (beam['decoded'] != beam['key_ons'] or
                                                       len({key['frame'] for key in beam['key_on_times']}) != beam['decoded']):
                    raise ValueError('Satellite Beam A3 dispatches did not each produce a distinct key-on')
            if args.satellite_wav:
                marker = result['satellite_audio']['effects']['aa']['key_on_times'][-1]
                with wave.open(str(path / 'satellite-audio.wav'), 'rb') as recording:
                    rate = recording.getframerate()
                    start = int(marker['seconds_from_reset'] * rate)
                    if start + rate > recording.getnframes():
                        raise ValueError('WAV recording ends before the last AA sample can play')
                    recording.setpos(start)
                    audio = recording.readframes(rate)
                    if len(audio) != rate * recording.getnchannels() * recording.getsampwidth():
                        raise ValueError('WAV recording is truncated at the last AA key-on')
                    if not any(audio):
                        raise ValueError('WAV recording is silent at the last AA key-on')
                    result['satellite_audio']['wav_sample_rate'] = rate
            if args.max_missed is not None and result['zero_update_frames'] > args.max_missed:
                raise ValueError(f"{result['zero_update_frames']} missed updates exceed the limit of {args.max_missed}")
            return dict(result, status='PASS', attempt=attempt, log=path.name)
        except (OSError, ValueError, EOFError, wave.Error) as exc:
            return dict(result, status='FAIL', error=str(exc), log=path.name)
    return dict(result, status='FAIL', error='fight did not start in three boot attempts')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('rom', 'bios-dir', 'output'):
        parser.add_argument(f'--{option}', type=lambda value: Path(value).resolve(), required=True)
    parser.add_argument('--mame', default='mame')
    parser.add_argument('--case', action='append', choices=CASES)
    parser.add_argument('--profile', action='append', choices=PROFILES)
    parser.add_argument('--mode', action='append', choices=('normal', 'dm'))
    parser.add_argument('--stage', action='append', choices=tuple(key[6:] for key in COMPACT_STAGE_BANKS))
    parser.add_argument('--side', action='append', type=int, choices=(1, 2))
    parser.add_argument('--frames', type=int, default=540)
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--timeout', type=float, default=140)
    parser.add_argument('--mirror', action='store_true', help='Both fighters execute the move')
    parser.add_argument('--defense', choices=('guard', 'neutral'), default='guard')
    parser.add_argument('--max-missed', type=int, help='Fail a replay above this number of video frames with no update')
    parser.add_argument('--satellite-audio', action='store_true',
                        help='Trace the Z80 and YM2610 on the 1200-frame Satellite Beam replay')
    parser.add_argument('--satellite-wav', action='store_true',
                        help='Also record the emulator audio for comparison with a physical MiSTer capture')
    parser.add_argument('--satellite-all-beam-starts', action='store_true',
                        help='Require a key-on for every A3 laser effect dispatched during the replay')
    parser.add_argument('--phase-trace', action='store_true',
                        help='Record and reconcile read-only update, IRQ ACK and floor-write phases')
    parser.add_argument('--raster', action='store_true',
                        help='Measure floor offsets and verify VRAM resumes during the combat replay')
    parser.add_argument('--packed-palettes', action='store_true',
                        help='Require zero reserved-palette sprite writes during raster combat')
    parser.add_argument('--turbo-movement', action='store_true',
                        help='Prototype +12.5%% walking displacement without changing display cadence')
    parser.add_argument('--native-turbo', choices=('normal', 'p1', 'p2', 'timeout'),
                        help='Exercise the speed selector, including P2 input rejection and the default timeout')
    parser.add_argument('--native-turbo-dashes', action='store_true',
                        help='Require forward or backward dash displacement during the native Turbo replay')
    args = parser.parse_args()
    if args.satellite_wav or args.satellite_all_beam_starts:
        args.satellite_audio = True
    if args.satellite_audio and args.turbo_movement:
        parser.error('Satellite Beam audio baselines require standard player movement')
    if args.native_turbo_dashes and not args.native_turbo:
        parser.error('--native-turbo-dashes requires --native-turbo')
    if args.native_turbo:
        if args.satellite_audio or args.turbo_movement:
            parser.error('--native-turbo requires the unmodified combat observer')
        try:
            args.turbo_symbols = json.loads((args.rom / 'turbo-symbols.json').read_text())
            native, scaled = (args.turbo_symbols[key] for key in ('turbo_native_step', 'turbo_scaled_step'))
            current = native == 0x9c58 and 0x2f2d0 <= scaled < 0x2f410
            historical = all(0x2cd2c <= pc < 0x2cf38 for pc in (native, scaled))
            if not (current or historical):
                raise ValueError('movement symbols do not match a supported program layout')
            if 'turbo_recovery' in args.turbo_symbols:
                for key in ('turbo_recovery', 'turbo_recovery_scaled', 'turbo_recovery_store'):
                    if not 0x2ec40 <= args.turbo_symbols[key] < 0x2ed34:
                        raise ValueError(f'{key} is outside the recovery preview reservation')
        except (OSError, KeyError, TypeError, ValueError) as error:
            parser.error(f'invalid native Turbo candidate symbol file: {error}')
    if not 240 <= args.frames <= 2400 or not 1 <= args.jobs <= 8 or not 0 < args.timeout < 500:
        parser.error('expected 240–2400 frames, 1–8 jobs and a positive timeout below 500 seconds')
    if args.max_missed is not None and args.max_missed < 0:
        parser.error('--max-missed must be nonnegative')
    if args.satellite_audio:
        if (args.case or ['kidd-upper']) != ['kidd-upper'] or (args.stage or ['1a']) != ['1a'] or (
                args.mode or ['dm']) != ['dm'] or (args.side or [1]) != [1] or args.mirror or args.defense != 'guard':
            parser.error('--satellite-audio requires Kidd Shark Upper against a guarding P2 on Death Match stage 1a')
        args.case, args.mode, args.stage, args.frames = ['kidd-upper'], ['dm'], ['1a'], max(args.frames, 1200)
    if args.packed_palettes and not args.raster:
        parser.error('--packed-palettes requires --raster')
    if args.raster and (args.mode or ['normal', 'dm']) != ['dm']:
        parser.error('--raster requires --mode dm')
    if not all((args.rom / name).is_file() for name in ('whpdm.zip', 'neogeo.xml')) or not args.bios_dir.is_dir():
        parser.error('supply the patched whpdm.zip, neogeo.xml and a BIOS folder')
    mame_version = subprocess.check_output([args.mame, '-version'], timeout=30, text=True).strip()
    args.output.mkdir(parents=True, exist_ok=False)
    jobs = [(case, profile, mode, stage, side)
            for case, profile, mode, side in product(args.case or CASES, args.profile or ['neogeo:euro'],
                                                      args.mode or ['normal', 'dm'], args.side or [1])
            for stage in (['00'] if mode == 'normal' else args.stage or ['17'])]
    report = dict(mame_version=mame_version, rom_sha256=hashlib.sha256((args.rom / 'whpdm.zip').read_bytes()).hexdigest(),
                  target_video_hz=round(VIDEO_RATE, 6), mirror=args.mirror, defense=args.defense,
                  turbo_movement=args.turbo_movement, native_turbo=args.native_turbo, packed_palettes=args.packed_palettes, phase_trace=args.phase_trace, results=[])
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for result in pool.map(lambda job: replay(args, job), jobs):
            report['results'].append(result)
            details = (f"{result['zero_update_frames']}/{result['frames']} missed updates, "
                       f"states {','.join(result['special_states'])}" if result['status'] == 'PASS' else result['error'])
            print(f"{result['status']} {result['profile']} {result['mode']}/{result['stage']} "
                  f"{result['case']} P{result['side']}  {details}", flush=True)
    (args.output / 'results.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    return int(any(row['status'] != 'PASS' for row in report['results']))


if __name__ == '__main__':
    raise SystemExit(main())

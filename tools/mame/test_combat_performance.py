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
PROFILES = ('aes:unibios40', 'aes:japan', 'neogeo:euro')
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


def raster_timing(log):
    """Require the actual observer peak and complete timer reload report."""
    lines = re.findall(r'^RASTER_TIMING timer_reload=([0-9a-f,]+) max_ack_to_write=(\d+)$', log, re.M)
    if len(lines) != 1 or int(lines[0][1]) <= 0:
        raise ValueError('missing or ambiguous measured raster timing')
    return dict(timer_reload=lines[0][0], max_ack_to_write=int(lines[0][1]))


def enforce_raster_limits(raster, max_floor_px=None, max_raster_cycles=None):
    if max_floor_px is not None and (raster['max_px'] > max_floor_px or raster['bad_frames_gt8']):
        raise ValueError(f"{raster['max_px']}px floor peak / {raster['bad_frames_gt8']} frames over 8px")
    if max_raster_cycles is not None and raster['max_ack_to_write'] > max_raster_cycles:
        raise ValueError(f"{raster['max_ack_to_write']} raster cycles exceed the allowed peak")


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
        WHPR_RASTER_CONTEXT=int(args.raster_context),
        WHPR_SPRITE_TRANSFER_TRACE=int(args.sprite_transfer_trace),
        WHPR_CPU_COST_TRACE=int(args.cpu_cost_trace),
        WHPR_SPRITE_BUS_TRACE=int(args.sprite_bus_trace),
        WHPR_SPRITE_PC_FRAME_TRACE=int(args.sprite_pc_frame_trace),
        WHPR_WAIT_COUNTER_TRACE=int(args.wait_counter_trace),
        WHPR_VBLANK_CREDIT_PROBE=int(args.vblank_credit_probe),
        WHPR_VBLANK_CREDIT_POLICY=args.vblank_credit_policy,
        WHPR_NATIVE_WAIT_FALLBACK_PC=args.native_wait_fallback_pc or '',
        WHPR_NATIVE_WAIT_ELIGIBLE_PC=args.native_wait_eligible_pc or '',
        WHPR_NATIVE_WAIT_BEAM_TRACE=int(args.native_wait_beam_trace),
        WHPR_FLOOR_LOOP_AUDIT=int(args.floor_producer_audit),
        WHPR_RASTER_REDUNDANCY=int(args.raster_redundancy),
        WHPR_RASTER_GAP_TRACE=int(args.raster_gap_trace),
        WHPR_CLEAR_TAIL_IRQ_TRACE=int(args.clear_tail_irq_trace),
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
    if args.cpu_cost_trace:
        cmd += ['-debug', '-debugger', 'none']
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
            if args.cpu_cost_trace:
                from dm_cpu_cost_gate import analyze as cpu_audit
                cost = cpu_audit(path / 'cadence.csv', path / 'cpu-cost.csv', path / 'cadence-phases.csv')
                (path / 'cpu-cost-audit.json').write_text(json.dumps(cost,indent=2)+'\n')
                if cost['status'] != 'PASS':
                    raise ValueError(f"CPU-cost audit {cost['status']}: {cost.get('reason','unknown')}")
                result['cpu_cost'] = {k:v for k,v in cost.items() if k != 'per_frame'}
            if args.wait_counter_trace:
                from dm_wait_counter_gate import analyze as wait_audit
                wait = wait_audit(path / 'cadence.csv', path / 'wait-counter.csv',native_poll=bool(args.native_wait_fallback_pc))
                (path / 'wait-counter-audit.json').write_text(json.dumps(wait,indent=2)+'\n')
                if wait['status'] != 'PASS':
                    raise ValueError(f"wait-counter audit {wait['status']}: {wait.get('reason','unknown')}")
                result['wait_counter'] = {k:v for k,v in wait.items() if k != 'pairs'}
                if args.native_wait_fallback_pc or args.vblank_credit_probe:
                    from dm_vblank_credit_gate import analyze as credit_audit
                    native = bool(args.native_wait_fallback_pc)
                    credit = credit_audit(path / 'cadence.csv', path / 'wait-counter.csv',
                                          path / ('wait-native.csv' if native else 'wait-credit.csv'),
                                          path / 'run.log', native=native,require_eligible=bool(args.native_wait_eligible_pc))
                    (path / 'credit-audit.json').write_text(json.dumps(credit,indent=2)+'\n')
                    if credit['status'] != 'PASS':
                        raise ValueError(f"VBlank credit audit {credit['status']}: {credit.get('reason','unknown')}")
                    result['credit_audit'] = {k:v for k,v in credit.items() if k != 'credits'}
                    if args.native_wait_beam_trace:
                        from dm_vblank_beam_gate import analyze as beam_audit
                        beam = beam_audit(path / 'cadence.csv', path / 'wait-counter.csv',
                                          path / 'wait-native.csv', path / 'wait-beam.csv', require_boundary=True)
                        (path / 'beam-audit.json').write_text(json.dumps(beam,indent=2)+'\n')
                        if beam['status'] != 'PASS':
                            raise ValueError(f"VBlank beam audit {beam['status']}: {beam.get('reason','boundary violation')}")
                        result['beam_audit'] = {k:v for k,v in beam.items() if k != 'credits'}
            if args.sprite_bus_trace:
                from dm_sprite_bus_gate import analyze as bus_audit
                bus = bus_audit(path / 'cadence.csv', path / 'sprite-bus.csv', path / 'sprite-bus-pcs.csv', path / 'run.log')
                if bus['status'] != 'PASS':
                    raise ValueError(f"sprite bus audit {bus['status']}: {bus.get('reason','unknown')}")
                result['sprite_bus'] = bus
                if args.sprite_pc_frame_trace:
                    from dm_sprite_frame_pc_gate import analyze as frame_pc_audit
                    fp = frame_pc_audit(path / 'cadence.csv',path / 'sprite-bus.csv',
                                        path / 'sprite-bus-pcs.csv',path / 'sprite-bus-frame-pcs.csv')
                    (path / 'sprite-frame-pc-audit.json').write_text(json.dumps(fp,indent=2)+'\n')
                    if fp['status'] != 'PASS':
                        raise ValueError(f"sprite frame-PC audit {fp['status']}: {fp.get('reason','unknown')}")
                    result['sprite_frame_pc'] = fp
                from dm_sprite_setup_gate import analyze as setup_audit
                setup = setup_audit(path / 'cadence.csv', path / 'sprite-bus.csv',
                    path / 'sprite-bus-pcs.csv', path / 'sprite-bus-setup.csv', path / 'run.log')
                (path / 'sprite-setup-audit.json').write_text(json.dumps(setup,indent=2)+'\n')
                if setup['status'] != 'PASS':
                    raise ValueError(f"sprite setup audit {setup['status']}: {setup.get('reason','unknown')}")
                result['sprite_setup'] = setup
                from dm_deadline_diagnostic import analyze as deadline_audit
                deadline = deadline_audit(path / 'cadence.csv', path / 'sprite-bus.csv')
                (path / 'deadline-audit.json').write_text(json.dumps(deadline,indent=2)+'\n')
                if deadline['status'] != 'PASS':
                    raise ValueError(f"deadline audit {deadline['status']}: {deadline.get('reason','unknown')}")
                result['deadline_diagnostic'] = {k:v for k,v in deadline.items() if k not in ('misses','intervals_detail')}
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
                result['raster'].update(raster_timing(log))
                if args.packed_palettes:
                    result['raster']['reserved_palette_writes'] = packed_palette_count(log)
                if result['raster']['outside_table_writes']:
                    raise ValueError('floor IRQ wrote a value sourced outside its table')
                enforce_raster_limits(result['raster'], args.max_floor_px, args.max_raster_cycles)
                if args.raster_context:
                    from dm_raster_context_gate import analyze as context_audit
                    audit = context_audit(path / 'run.log', path / 'raster_context.tsv')
                    if audit['status'] != 'PASS':
                        raise ValueError(f"VRAM context audit {audit['status']}: {audit.get('reason','unresolved or incorrect resume')}")
                    result['raster_context'] = {k:v for k,v in audit.items() if k != 'pcs'}

                if args.sprite_transfer_trace:
                    from dm_sprite_transfer_gate import analyze as transfer_audit
                    audit = transfer_audit(path / 'run.log', path / 'sprite_transfer.tsv')
                    if audit['status'] != 'PASS':
                        raise ValueError(f"sprite transfer audit {audit['status']}: {audit.get('reason', 'invalid SCB4 address')}")
                    result['sprite_transfer'] = audit

                if args.floor_producer_audit:
                    from dm_floor_producer_gate import analyze as producer_audit
                    audit = producer_audit(log)
                    if audit['status'] != 'PASS':
                        raise ValueError(f"floor producer audit {audit['status']}: {audit.get('reason','unresolved producer')}")
                    result['floor_producer'] = audit
                if args.raster_gap_trace:
                    from dm_raster_gap_gate import analyze as gap_audit
                    gaps = gap_audit(path / 'run.log', path / 'raster-groups.tsv', path / 'cadence.csv')
                    (path / 'raster-gap-audit.json').write_text(json.dumps(gaps,indent=2)+'\n')
                    if gaps['status'] != 'PASS':
                        raise ValueError(f"raster group audit {gaps['status']}: {gaps.get('reason','unknown')}")
                    result['raster_gap_audit'] = gaps
                    if args.clear_tail_irq_trace:
                        from dm_scb3_clear_irq_gate import analyze as clear_audit
                        clear = clear_audit(path / 'raster-groups.tsv',path / 'scb3-clear-irq.tsv',path / 'cadence.csv')
                        (path / 'scb3-clear-irq-audit.json').write_text(json.dumps(clear,indent=2)+'\n')
                        if clear['status'] != 'PASS':
                            raise ValueError(f"SCB3 clear-tail audit {clear['status']}: {clear.get('reason','restore mismatch')}")
                        result['scb3_clear_irq'] = clear
                if args.raster_redundancy:
                    matches = re.findall(r'^RASTER_REDUNDANCY comparable=(\d+) unchanged=(\d+) unchanged_written=(\d+)$', log, re.M)
                    if len(matches) != 1:
                        raise ValueError('missing or ambiguous raster redundancy observations')
                    comparable, unchanged, written = map(int, matches[0])
                    if not 0 <= written <= unchanged <= comparable or comparable == 0:
                        raise ValueError('invalid redundancy observation counts')
                    result['raster_redundancy'] = dict(comparable=comparable, unchanged=unchanged, unchanged_written=written)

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
    parser.add_argument('--max-floor-px', type=int, help='Fail if measured floor peak exceeds this bound (or any frame exceeds 8px)')
    parser.add_argument('--max-raster-cycles', type=int, help='Fail if measured IRQ ACK-to-floor-write peak exceeds this bound')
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
    parser.add_argument('--raster-context', action='store_true', help='Require independent VRAMMOD audit on each raster replay')
    parser.add_argument('--native-wait-beam-trace', action='store_true', help='Read-only beam position at native wait entry and poll')
    parser.add_argument('--native-wait-eligible-pc', help='Read-only observer of single eligible counter read, hex PC')
    parser.add_argument('--native-wait-fallback-pc', help='Read-only first-poll observer for a native candidate, hex fallback read PC')
    parser.add_argument('--vblank-credit-policy', choices=('all','neutral','stable'), default='all', help='Diagnostic credit eligibility policy')
    parser.add_argument('--vblank-credit-probe', action='store_true', help='Diagnostic only: intercept one native wait read after an observed VBlank')
    parser.add_argument('--wait-counter-trace', action='store_true', help='Read-only VBlank counter snapshots at native wait entry')
    parser.add_argument('--sprite-pc-frame-trace', action='store_true', help='Read-only per-frame PC and VRAM region counts')
    parser.add_argument('--sprite-bus-trace', action='store_true', help='Read-only VRAM bus activity without debugger')
    parser.add_argument('--cpu-cost-trace', action='store_true', help='Profile native foreground and IRQ span cycles with MAME debugger')
    parser.add_argument('--sprite-transfer-trace', action='store_true', help='Record and reconcile read-only sprite-transfer IRQ context')
    parser.add_argument('--floor-producer-audit', action='store_true', help='Require complete independent floor-table arithmetic observations')
    parser.add_argument('--clear-tail-irq-trace', action='store_true', help='Read-only SCB3 clear-tail IRQ restore observations')
    parser.add_argument('--raster-gap-trace', action='store_true', help='Read-only detailed raster gap and skipped-write accounting')
    parser.add_argument('--raster-redundancy', action='store_true', help='Measure already-equal raster groups without changing IRQ behavior')
    parser.add_argument('--packed-palettes', action='store_true',
                        help='Require zero reserved-palette sprite writes during raster combat')
    parser.add_argument('--turbo-movement', action='store_true',
                        help='Prototype +12.5%% walking displacement without changing display cadence')
    parser.add_argument('--native-turbo', choices=('normal', 'p1', 'p2', 'timeout'),
                        help='Exercise the speed selector, including P2 input rejection and the default timeout')
    parser.add_argument('--native-turbo-dashes', action='store_true',
                        help='Require forward or backward dash displacement during the native Turbo replay')
    args = parser.parse_args()
    if args.native_wait_fallback_pc and (not args.wait_counter_trace or args.vblank_credit_probe or not re.fullmatch(r'[0-9a-fA-F]{4,6}',args.native_wait_fallback_pc)):
        parser.error('native wait observer needs --wait-counter-trace, hex PC, and no intervention')
    if args.native_wait_eligible_pc and (not args.native_wait_fallback_pc or not args.native_wait_beam_trace or not re.fullmatch(r'[0-9a-fA-F]{4,6}',args.native_wait_eligible_pc) or int(args.native_wait_eligible_pc,16)==int(args.native_wait_fallback_pc,16)):
        parser.error('eligible counter observer needs distinct hex PC and native beam audit')
    if args.native_wait_beam_trace and not args.native_wait_fallback_pc:
        parser.error('--native-wait-beam-trace requires --native-wait-fallback-pc')
    if args.vblank_credit_probe and not args.wait_counter_trace:
        parser.error('--vblank-credit-probe requires --wait-counter-trace')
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
    if args.max_floor_px is not None and not 0 <= args.max_floor_px <= 8:
        parser.error('--max-floor-px must be between 0 and 8')
    if args.max_raster_cycles is not None and args.max_raster_cycles <= 0:
        parser.error('--max-raster-cycles must be positive')
    if (args.max_floor_px is not None or args.max_raster_cycles is not None) and not args.raster:
        parser.error('raster limits require --raster')
    if args.cpu_cost_trace and not args.phase_trace:
        parser.error('--cpu-cost-trace requires --phase-trace')
    if args.sprite_transfer_trace and not args.raster_context:
        parser.error('--sprite-transfer-trace requires --raster-context')
    if args.sprite_pc_frame_trace and not args.sprite_bus_trace:
        parser.error('--sprite-pc-frame-trace requires --sprite-bus-trace')
    if args.clear_tail_irq_trace and not (args.raster_gap_trace and args.raster_context):
        parser.error('--clear-tail-irq-trace requires raster gap and context traces')
    if args.raster_context and not args.raster:
        parser.error('--raster-context requires --raster')
    if (args.floor_producer_audit or args.raster_redundancy or args.raster_gap_trace) and not args.raster:
        parser.error('floor producer audit and redundancy observations require --raster')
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
                  turbo_movement=args.turbo_movement, native_turbo=args.native_turbo, packed_palettes=args.packed_palettes, phase_trace=args.phase_trace, cpu_cost_trace=args.cpu_cost_trace, sprite_bus_trace=args.sprite_bus_trace, sprite_pc_frame_trace=args.sprite_pc_frame_trace, wait_counter_trace=args.wait_counter_trace, vblank_credit_probe=args.vblank_credit_probe, vblank_credit_policy=args.vblank_credit_policy, native_wait_fallback_pc=args.native_wait_fallback_pc, native_wait_eligible_pc=args.native_wait_eligible_pc, raster_gap_trace=args.raster_gap_trace, clear_tail_irq_trace=args.clear_tail_irq_trace, native_wait_beam_trace=args.native_wait_beam_trace, results=[])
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

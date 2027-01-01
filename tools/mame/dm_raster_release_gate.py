#!/usr/bin/env python3
"""Compare matched combat replays against independent geometry and cadence references.

A faster experimental ROM can serve as the cadence target even if its geometry failed.
The known-good geometry reference is never replaced by that experimental result.
Only numerical diagnostics are read; this script does not read or fetch any ROM.
"""
import argparse
import json
from pathlib import Path
import re
import sys
from test_combat_performance import raster_timing, packed_palette_count

SETTINGS = ('mame_version', 'target_video_hz', 'mirror', 'defense',
            'turbo_movement', 'native_turbo', 'packed_palettes', 'phase_trace')
CASE_KEYS = ('profile', 'mode', 'stage', 'case', 'side')
DEFAULT_PROFILES = ('aes:japan', 'neogeo:euro')
DEFAULT_STAGES = ('16', '19')


def key(row):
    return tuple(row[k] for k in CASE_KEYS)


def line_metrics(log, prefix, names):
    matches = [line for line in log.splitlines() if line.startswith(prefix + ' ')]
    if len(matches) != 1:
        raise ValueError(f'missing or ambiguous {prefix}')
    pairs = re.findall(r'(\w+)=(\d+)', matches[0])
    values = {k: int(v) for k, v in pairs}
    if len(values) != len(pairs) or not set(names) <= values.keys():
        raise ValueError(f'incomplete {prefix}')
    return {k: values[k] for k in names}


def load_runs(dirs, keys, require_geometry=True):
    rows = {}
    identity = None
    for folder in dirs:
        folder = Path(folder).resolve()
        data = json.loads((folder / 'results.json').read_text())
        if data.get('vblank_credit_probe'):
            raise ValueError(f'{folder}: VBlank credit intervention is diagnostic only')
        if data.get('cpu_cost_trace') or any('cpu_cost' in r for r in data.get('results', [])):
            raise ValueError(f'{folder}: debugger CPU-cost trace is diagnostic only')
        if not isinstance(data.get('rom_sha256'), str) or not re.fullmatch('[0-9a-f]{64}', data['rom_sha256']):
            raise ValueError(f'{folder}: missing ROM fingerprint')
        ident = (data['rom_sha256'], tuple(data[k] for k in SETTINGS))
        if identity is not None and ident != identity:
            changed = (['rom_sha256'] if ident[0] != identity[0] else []) + [
                k for k, a, b in zip(SETTINGS, ident[1], identity[1]) if a != b]
            raise ValueError(f'{folder}: inconsistent ROM or replay settings: {", ".join(changed)}')
        identity = ident
        for row in data['results']:
            k = key(row)
            if k not in keys:
                continue
            if k in rows:
                raise ValueError(f'duplicate replay {k}')
            if row.get('status') != 'PASS':
                # A rejected floor experiment can still be the cadence target,
                # but it must have completed the exact replay with counters.
                if require_geometry or row.get('status') != 'FAIL':
                    raise ValueError(f'incomplete replay {k}')
            counters = ('frames', 'zero_update_frames', 'double_update_frames',
                        'frames_without_video_irq_ack')
            if any(type(row.get(field)) is not int or row[field] < 0 for field in counters):
                raise ValueError(f'invalid cadence counters {k}')
            if (row['frames'] < 1198 or row['zero_update_frames'] > row['frames'] or
                row['double_update_frames'] or row['frames_without_video_irq_ack']):
                raise ValueError(f'not a complete one-update replay {k}')
            record = {field: row[field] for field in counters}
            record['attempt'] = row.get('attempt')
            if type(record['attempt']) is not int or record['attempt'] < 0:
                raise ValueError(f'unknown replay phase {k}')
            path = (folder / row['log'] / 'run.log').resolve()
            if not path.is_relative_to(folder):
                raise ValueError('replay log escapes its directory')
            log = path.read_text()
            if 'VBLANK_CREDIT_PROBE diagnostic_only=1' in log:
                raise ValueError(f'{folder}: VBlank credit intervention is diagnostic only')
            if 'CPU_COST frames=' in log:
                raise ValueError(f'{folder}: debugger CPU-cost trace is diagnostic only')
            if data.get('native_wait_fallback_pc') or data.get('native_wait_eligible_pc') or (path.parent / 'wait-native.csv').exists():
                from dm_vblank_credit_gate import analyze as credit_audit
                audit = credit_audit(path.parent / 'cadence.csv', path.parent / 'wait-counter.csv',
                                     path.parent / 'wait-native.csv', path, native=True,require_eligible=bool(data.get('native_wait_eligible_pc')))
                if audit['status'] != 'PASS' or audit['frames'] != row['frames']:
                    raise ValueError(f'{folder}: missing or failed native VBlank accounting')
                # A counter increment alone is not sufficient. Require raw
                # beam-boundary evidence for every native credit candidate.
                if audit['credit_count'] or audit.get('natural_crossings') or data.get('native_wait_beam_trace') or data.get('native_wait_eligible_pc'):
                    from dm_vblank_beam_gate import analyze as beam_audit
                    beam = beam_audit(path.parent / 'cadence.csv',path.parent / 'wait-counter.csv',
                                      path.parent / 'wait-native.csv',path.parent / 'wait-beam.csv',
                                      require_boundary=True)
                    if beam['status'] != 'PASS':
                        raise ValueError(f'{folder}: missing or failed native VBlank beam accounting')
            if data.get('raster_gap_trace') or (path.parent / 'raster-groups.tsv').exists():
                from dm_raster_gap_gate import analyze as gap_audit
                audit = gap_audit(path, path.parent / 'raster-groups.tsv', path.parent / 'cadence.csv')
                if audit['status'] != 'PASS':
                    raise ValueError(f'{folder}: missing or failed raster group accounting')
            if data.get('clear_tail_irq_trace') or (path.parent / 'scb3-clear-irq.tsv').exists():
                from dm_scb3_clear_irq_gate import analyze as clear_audit
                clear = clear_audit(path.parent / 'raster-groups.tsv',path.parent / 'scb3-clear-irq.tsv',
                                    path.parent / 'cadence.csv')
                if clear['status'] != 'PASS':
                    raise ValueError(f'{folder}: missing or failed SCB3 clear-tail accounting')
            if data.get('sprite_pc_frame_trace') or (path.parent / 'sprite-bus-frame-pcs.csv').exists():
                from dm_sprite_frame_pc_gate import analyze as frame_pc_audit
                fp=frame_pc_audit(path.parent/'cadence.csv',path.parent/'sprite-bus.csv',path.parent/'sprite-bus-pcs.csv',path.parent/'sprite-bus-frame-pcs.csv')
                if fp['status'] != 'PASS':raise ValueError(f'{folder}: missing or failed sprite frame-PC accounting')
            if require_geometry:
                if log.splitlines().count(f"RASTER_RESULT PASS stage={row['stage']} reset=0") != 1:
                    raise ValueError(f'invalid raster result {k}')
                record.update(raster_timing(log))
                record.update(line_metrics(log, 'RASTER_VRAM', ('bad_resumes',)))
                record.update(line_metrics(log, 'RASTER', ('samples', 'skipped', 'max_px', 'bad_frames_gt8', 'outside_table_writes')))
                record.update(line_metrics(log, 'RASTER_COVERAGE', ('measured_frames', 'unmeasured_samples')))
                if data['packed_palettes']:
                    record['reserved_palette_writes'] = packed_palette_count(log)
                if record['samples'] <= 0 or record['skipped'] > record['samples'] or record['measured_frames'] < row['frames']:
                    raise ValueError(f'insufficient raster coverage {k}')
                for field in ('max_px', 'samples', 'skipped', 'bad_frames_gt8', 'outside_table_writes', 'measured_frames'):
                    if record[field] != row['raster'].get(field):
                        raise ValueError(f'JSON/log disagree: {k} {field}')
            rows[k] = record
    if set(rows) != set(keys):
        raise ValueError(f'missing replays: {sorted(set(keys) - set(rows))}')
    return identity, rows


def compare(before, after, target):
    reasons = []
    if not (before['frames'] == after['frames'] == target['frames'] and
            before['attempt'] == after['attempt'] == target['attempt']):
        reasons.append('replay length or boot phase changed')
    if after['zero_update_frames'] > min(before['zero_update_frames'], target['zero_update_frames']):
        reasons.append('cadence target not met')
    if after['max_px'] > before['max_px'] or after['bad_frames_gt8']:
        reasons.append('floor geometry regressed')
    if after['timer_reload'] != before['timer_reload']:
        reasons.append('native raster period changed')
    if after['max_ack_to_write'] > before['max_ack_to_write']:
        reasons.append('peak IRQ latency increased')
    if after['bad_resumes'] or after['outside_table_writes'] or after.get('reserved_palette_writes', 0):
        reasons.append('VRAM safety violation')
    if after['measured_frames'] < before['measured_frames']:
        reasons.append('raster frame coverage decreased')
    # Expose scanline sampling gaps independently of the visible frame count.
    # Do not silently classify a thinner observation as an equivalent capture.
    if after['unmeasured_samples'] > before['unmeasured_samples']:
        reasons.append('more unmeasured raster groups')
    if after['skipped'] > before['skipped']:
        reasons.append('more skipped raster samples')
    return reasons


def gameplay_paths(dirs, keys):
    paths = {}
    for folder in dirs:
        folder = Path(folder).resolve()
        data = json.loads((folder / 'results.json').read_text())
        for row in data['results']:
            k = key(row)
            if k not in keys:
                continue
            trace = (folder / row['log'] / 'frames.csv').resolve()
            if not trace.is_relative_to(folder) or k in paths:
                raise ValueError(f'invalid or duplicate gameplay path {k}')
            paths[k] = trace
    if set(paths) != set(keys):
        raise ValueError('missing gameplay paths')
    return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', action='append', required=True, type=Path)
    parser.add_argument('--candidate', action='append', required=True, type=Path)
    parser.add_argument('--cadence-target', action='append', type=Path)
    parser.add_argument('--gameplay-reference', action='append', type=Path,
                        help='Also require equivalent state and damage transitions against recorded frames.csv')
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    keys = [(profile, 'dm', stage, 'kidd-upper', 1)
            for profile in DEFAULT_PROFILES for stage in DEFAULT_STAGES]
    try:
        bident, before = load_runs(args.baseline, keys)
        aident, after = load_runs(args.candidate, keys)
        tident, target = load_runs(args.cadence_target or args.baseline, keys, False)
        if bident[1] != aident[1] or bident[1] != tident[1]:
            changed = [k for k, b, a, t in zip(SETTINGS, bident[1], aident[1], tident[1])
                       if b != a or b != t]
            raise ValueError(f'replay settings differ across references: {", ".join(changed)}')
        if args.gameplay_reference:
            gident, gameplay = load_runs(args.gameplay_reference, keys)
            if gident[1] != aident[1]:
                raise ValueError('gameplay reference replay settings differ')
            gp = gameplay_paths(args.gameplay_reference, keys)
            ap = gameplay_paths(args.candidate, keys)
    except (ValueError, KeyError, OSError, TypeError) as exc:
        parser.exit(2, f'INCOMPLETE: {exc}\n')
    rows = []
    for k in keys:
        b, a, t = before[k], after[k], target[k]
        reasons = compare(b, a, t)
        game = None
        if args.gameplay_reference:
            from dm_combat_equivalence_gate import compare as compare_gameplay
            game = compare_gameplay(gp[k], ap[k])
            if gameplay[k]['attempt'] != a['attempt'] or gameplay[k]['frames'] != a['frames']:
                reasons.append('gameplay reference boot phase or frame length differs')
            if game['status'] != 'PASS':
                reasons.append('gameplay equivalence '+game['status'])
        row = dict(zip(CASE_KEYS, k)) | dict(status='FAIL' if reasons else 'PASS',
                    reasons=reasons, before=b, after=a, cadence_target=t['zero_update_frames'])
        if game is not None:
            row['gameplay'] = game
        rows.append(row)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(dict(baseline_sha=bident[0], candidate_sha=aident[0],
                        target_sha=tident[0], results=rows), indent=2)+'\n')
    for row in rows:
        print(row['profile'],row['stage'],row['status'], '; '.join(row['reasons']))
    return int(any(row['status']!='PASS' for row in rows))


if __name__ == '__main__':
    sys.exit(main())

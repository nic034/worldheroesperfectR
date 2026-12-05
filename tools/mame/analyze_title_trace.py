#!/usr/bin/env python3
"""Independent title trace checks. MAME tap timing is diagnostic, not bus certification."""
import argparse
import csv
import itertools
import json
from collections import Counter
from pathlib import Path

CLOCK = 12_000_000
TITLE = range(355, 375)
VBLANK = 30_720


def sprites_on_line(words, line):
    y = rows = 0
    active = []
    for i, word in enumerate(words):
        if not word & 64:
            y, rows = (512 - (word >> 7)) & 511, word & 63
        if rows and (rows >= 32 or ((line - y) & 511) < rows * 16):
            active.append(i)
    return active


def required_gap(prev, current):
    if prev == ('W', 0x3c0000) and current[0] == 'R':
        return 16
    if prev == ('W', 0x3c0002) and current == ('W', 0x3c0000):
        return 16
    if prev == ('W', 0x3c0002) and current == ('W', 0x3c0002):
        return 12
    return 0


def records(path):
    with path.open(newline='') as f:
        yield from csv.DictReader(f, delimiter='\t')


def audit(root, first_line, last_line):
    issues = Counter()
    examples = {}
    counts = Counter()
    def mark(key, detail):
        issues[key] += 1
        examples.setdefault(key, detail)
    previous = None
    bank_start = None
    max_bank_cycles = 0
    for r in records(root / 'title_bus.tsv'):
        t = float(r['time_s'])
        pc, sr, addr, data = (int(r[k], 16) for k in ('pc', 'sr', 'address', 'data'))
        op = r['op']
        patched = 0x230200 <= pc < 0x231000 or 0x4d7b8 <= pc < 0x4d840
        if addr == 0x3c000c and op == 'W':
            counts['vblank_ack'] += bool(data & 4)
            counts['raster_ack'] += bool(data & 2)
        if not patched:
            continue
        counts['patched_bus_events'] += 1
        if addr == 0x2ffff0 and op == 'W':
            if data == 1:
                if bank_start is not None:
                    mark('nested_bank', r)
                bank_start = t
                counts['bank_entries'] += 1
                previous = None
            elif data == 0:
                if bank_start is None:
                    mark('bank_exit_without_entry', r)
                else:
                    elapsed = round((t - bank_start) * CLOCK)
                    max_bank_cycles = max(max_bank_cycles, elapsed)
                    if elapsed > VBLANK:
                        mark('bank_interval_exceeds_ntsc_vblank', r)
                bank_start = None
                previous = None
            else:
                mark('unexpected_bank', r)
            if sr & 0x700 != 0x700:
                mark('bank_write_without_irq_mask', r)
        if 0x230200 <= pc < 0x231000 and bank_start is None:
            mark('banked_pc_without_observed_entry', r)
        if addr in (0x3c0000, 0x3c0002):
            counts['vram_' + op] += 1
            if previous:
                pt, p = previous
                need = required_gap(p, (op, addr))
                delta = (t - pt) * CLOCK
                if delta < -0.01:
                    mark('nonmonotonic_tap_time', r)
                if need and delta < need - 0.01:
                    mark('tap_gap_below_spec_diagnostic', {'cycles': delta, 'required': need, 'event': r})
            previous = t, (op, addr)
        if 0x401f00 <= addr < 0x401f60 and op == 'W':
            counts['palette_writes'] += 1
            if float(r['to_vblank_start']) < float(r['to_vblank_end']):
                mark('palette_outside_vblank_diagnostic', r)
    if bank_start is not None:
        mark('unterminated_bank_interval', {})
    active_frames = set()
    expected_frames = set()
    prev_active = False
    prev_age = None
    for r in records(root / 'title_frames.tsv'):
        n, tag, scb3 = int(r['frame']), int(r['tag'], 16), int(r['scb3'], 16)
        active = r['active'] == '1'
        counts['frames'] += 1
        if active or prev_active:
            expected_frames.add(n)
        if active:
            active_frames.add(n)
            if tag >> 8 != 0x57 or scb3 != 0xf80e:
                mark('inconsistent_title_marker', r)
            age = tag & 255
            expected = 0 if prev_age is None else (128 if prev_age == 255 else prev_age + 1)
            if age != expected:
                mark('age_discontinuity', r)
            if age == 255:
                counts['cycle_ends'] += 1
            prev_age = age
        else:
            if prev_active:
                counts['title_exits'] += 1
            prev_age = None
        prev_active = active
    observed = set()
    max_sprites = 0
    for n, group in itertools.groupby(records(root / 'title_scb.tsv'), key=lambda r: int(r['frame'])):
        batch = list(group)
        if n in observed or [int(r['sprite']) for r in batch] != list(range(381)):
            mark('invalid_sprite_snapshot', {'frame': n})
            continue
        observed.add(n)
        words = [int(r['scb3'], 16) for r in batch]
        if n in active_frames:
            for i in TITLE:
                if words[i] != 0xf80e or len(batch[i]['tile_words'].split(',')) != 28:
                    mark('title_sprite_incomplete', {'frame': n, 'sprite': i})
            for line in range(first_line, last_line + 1):
                ids = sprites_on_line(words, line)
                max_sprites = max(max_sprites, len(ids))
                if any(i in TITLE for i in ids[96:]):
                    mark('title_sprite_dropped_by_line_limit', {'frame': n, 'line': line, 'count': len(ids)})
        else:
            for i in TITLE:
                if words[i] & 63:
                    mark('title_exit_sprite_not_cleared', {'frame': n, 'sprite': i})
    if observed != expected_frames:
        mark('missing_or_extra_snapshots', {'missing': len(expected_frames - observed), 'extra': len(observed - expected_frames)})
    for key in ('bank_entries', 'vram_R', 'vram_W', 'palette_writes', 'vblank_ack', 'cycle_ends', 'title_exits'):
        if not counts[key]:
            mark('missing_coverage', key)
    return {'status': 'INVESTIGATE' if issues else 'TRACE_CHECKS_PASS_NOT_HARDWARE_CERTIFIED',
            'counts': dict(counts), 'active_frames': len(active_frames), 'max_bank_cycles_estimate': max_bank_cycles,
            'max_sprites_snapshot': max_sprites, 'issues': dict(issues), 'first_examples': examples}


def selftest():
    words = [0] * 381
    words[0] = 0xf80e
    words[1] = 64  # inherits height and Y, including a zero local height
    words[355] = 0xf80e
    assert sprites_on_line(words, 16) == [0, 1, 355]
    assert sprites_on_line(words, 240) == []
    words[:96] = [0xf80e] * 96
    assert sprites_on_line(words, 16)[96:] == [355]
    words[0] = 0x20
    assert 0 in sprites_on_line(words, 500)
    assert required_gap(('W', 0x3c0000), ('R', 0x3c0000)) == 16
    assert required_gap(('W', 0x3c0002), ('W', 0x3c0000)) == 16
    assert required_gap(('W', 0x3c0002), ('W', 0x3c0002)) == 12
    assert required_gap(('W', 0x3c0000), ('W', 0x3c0002)) == 0
    print('8 synthetic checks passed; no ROM execution')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('trace', nargs='?', type=Path)
    p.add_argument('--selftest', action='store_true')
    p.add_argument('--first-line', type=int, default=16)
    p.add_argument('--last-line', type=int, default=239)
    a = p.parse_args()
    if a.selftest:
        selftest()
    else:
        if not a.trace or not 0 <= a.first_line <= a.last_line <= 511:
            p.error('trace directory and valid line range required')
        result = audit(a.trace, a.first_line, a.last_line)
        print(json.dumps(result, indent=2))
        raise SystemExit(1 if result['issues'] else 0)

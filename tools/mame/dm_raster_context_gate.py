#!/usr/bin/env python3
"""Verify the optional read-only raster context audit and summarize evidence.

An observed next-access type is not proof of a globally safe restore rule.
This gate deliberately separates audit completeness from gameplay/geometry.
It never treats an absent MOD audit or a zero-check replay as a pass.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re

FIELDS = ('contexts', 'observed', 'unresolved', 'mod_checks',
          'mod_replaced', 'mod_unresolved', 'mod_errors', 'mod_started',
          'mod_terminal', 'mod_partial')
COLUMNS = ('frame', 'line', 'interrupted_pc', 'address', 'modulo',
           'access_pc', 'kind', 'access_address', 'access_modulo')
KINDS = {'address', 'modulo', 'read', 'write'}


def analyze(log: Path, trace: Path) -> dict:
    try:
        lines = log.read_text(errors='replace').splitlines()
        markers = [line for line in lines if line.startswith('RASTER_CONTEXT ')]
        if len(markers) != 1:
            raise ValueError('expected exactly one context summary')
        pattern = r'RASTER_CONTEXT ' + ' '.join(fr'{k}=(\d+)' for k in FIELDS)
        match = re.fullmatch(pattern, markers[0])
        if not match:
            raise ValueError('malformed context summary')
        metrics = dict(zip(FIELDS, map(int, match.groups())))
        if any('[LUA ERROR]' in line for line in lines):
            raise ValueError('Lua error')
        if not metrics['contexts'] or not metrics['mod_checks']:
            raise ValueError('missing interrupted or MOD validation coverage')
        if metrics['contexts'] != metrics['observed'] + metrics['unresolved']:
            raise ValueError('context accounting mismatch')
        if metrics['mod_errors'] > metrics['mod_checks'] or metrics['mod_unresolved'] + metrics['mod_terminal'] > 1:
            raise ValueError('invalid MOD accounting')
        if metrics['mod_started'] != sum(metrics[key] for key in
            ('mod_checks','mod_replaced','mod_unresolved','mod_terminal')):
            raise ValueError('MOD guard accounting mismatch')
        mismatch_lines = sum(line.startswith('RASTER_MOD_MISMATCH ') for line in lines)
        if mismatch_lines != metrics['mod_errors']:
            raise ValueError('MOD mismatch count differs from detailed log')
        counts = defaultdict(Counter)
        moduli = defaultdict(set)
        seen = set()
        with trace.open(newline='') as f:
            reader = csv.DictReader(f, delimiter='\t')
            if tuple(reader.fieldnames or ()) != COLUMNS:
                raise ValueError('bad context trace header')
            for row in reader:
                if None in row or any(v is None for v in row.values()):
                    raise ValueError('ragged context row')
                frame, line = int(row['frame']), int(row['line'])
                if frame < 0 or not 24 <= line < 239:
                    raise ValueError('invalid context frame/line')
                for k, width in [('interrupted_pc',6), ('access_pc',6),
                                 ('address',4), ('modulo',4),
                                 ('access_address',4), ('access_modulo',4)]:
                    if not re.fullmatch(fr'[0-9a-f]{{{width}}}', row[k]):
                        raise ValueError('invalid hexadecimal trace field')
                if row['kind'] not in KINDS:
                    raise ValueError('unknown access type')
                # A nested/repeated IRQ may share a frame and line. Do not
                # collapse those observations into one.
                pc = row['interrupted_pc']
                counts[pc][row['kind']] += 1
                moduli[pc].add(row['modulo'])
                seen.add((frame,line))
        observed = sum(sum(c.values()) for c in counts.values())
        if observed != metrics['observed']:
            raise ValueError('trace row count differs from summary')
        return dict(status='FAIL' if metrics['mod_errors'] else
                    'OPEN' if metrics['mod_unresolved'] or metrics['mod_partial'] else 'PASS',
                    **metrics, distinct_scanline_positions=len(seen),
                    pcs={pc:dict(accesses=dict(counts[pc]), moduli=sorted(moduli[pc]))
                         for pc in sorted(counts)})
    except (OSError, ValueError, TypeError, csv.Error, KeyError) as exc:
        return dict(status='INCOMPLETE', reason=str(exc))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    parser.add_argument('trace', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    result = analyze(args.log, args.trace)
    rendered = json.dumps(result, indent=2)+'\n'
    if args.out:
        args.out.write_text(rendered)
    print(result['status'], {key:result.get(key) for key in FIELDS}, result.get('reason',''))
    return int(result['status'] != 'PASS')


if __name__ == '__main__':
    raise SystemExit(main())

#!/usr/bin/env python3
"""Audit observed sprite-transfer IRQ state, not unobserved native paths.

The SCB3-to-SCB4 window must point at 0x8400 + the active object column.
An absent window is NO_COVERAGE when explicitly required, never a proof.
The companion raster-context gate still checks actual VRAM resumes.
"""
import argparse
import csv
import json
from pathlib import Path
import re
from collections import Counter

PREFIX = ('frame','line','pc','address','modulo',*(f'd{i}' for i in range(8)),
          *(f'a{i}' for i in range(6)),'object_col')


def analyze(log, trace, *, require_cc=False, require_scb3=False):
    try:
        counts = re.findall(r'^SPRITE_TRANSFER samples=(\d+)$', log.read_text(errors='replace'), re.M)
        if len(counts) != 1:
            raise ValueError('missing or ambiguous transfer summary')
        rows = 0
        cc = 0
        fresh = 0
        scb3 = 0
        errors = []
        pcs = Counter()
        with trace.open(newline='') as f:
            reader = csv.DictReader(f, delimiter='\t')
            header = tuple(reader.fieldnames or ())
            # R11 early recordings used a misleading name: the value is merely
            # the first longword beyond the exception frame, not always a PC.
            if header not in (PREFIX+('stack_long_after_exception',), PREFIX+('return_pc',)):
                raise ValueError('bad transfer trace header')
            for row in reader:
                if None in row or any(v is None for v in row.values()):
                    raise ValueError('ragged transfer row')
                frame, line = int(row['frame']), int(row['line'])
                if frame < 0 or not 24 <= line < 239:
                    raise ValueError('invalid frame/line')
                for key in header[2:]:
                    width = 6 if key == 'pc' else 4 if key in ('address','modulo','object_col') else 8
                    if not re.fullmatch(fr'[0-9a-f]{{{width}}}', row[key]):
                        raise ValueError(f'invalid {key}')
                pc = int(row['pc'],16)
                if not (0xbc12 <= pc < 0xbf2a or 0xcb00 <= pc <= 0xcce4):
                    raise ValueError('PC outside trace coverage')
                rows += 1
                pcs[row['pc']] += 1
                if 0xcb2c <= pc < 0xcc50:
                    fresh += 1
                if 0xbcca <= pc < 0xbcd2:
                    scb3 += 1
                    idx, col, addr, mod, a2 = (int(row[k],16) for k in ('d0','object_col','address','modulo','a2'))
                    if (idx > 0x3fe or idx % 2 or col != idx // 2 or addr != 0x8200 + idx // 2 + 1
                            or mod != 1 or a2 != 0x3c0002):
                        errors.append(dict(frame=frame,line=line,pc=row['pc'],address=row['address'],
                                           object_col=row['object_col'],d0=row['d0'],a2=row['a2'],modulo=row['modulo']))
                if 0xcc66 <= pc < 0xcc84:
                    cc += 1
                    obj, col, addr, mod, a2 = (int(row[k],16) for k in ('a0','object_col','address','modulo','a2'))
                    if (not 0x100000 <= obj <= 0x10ffe0 or obj % 2 or col > 0x1ff
                            or addr != 0x8400+col or a2 != 0x3c0002 or mod not in (0x0200,0xfe01)):
                        errors.append(dict(frame=frame,line=line,pc=row['pc'],address=row['address'],
                                           object_col=row['object_col'],a0=row['a0'],a2=row['a2'],modulo=row['modulo']))
        if rows != int(counts[0]):
            raise ValueError('row count differs from summary')
        return dict(status='FAIL' if errors else 'NO_COVERAGE' if not rows or (require_cc and not cc) or (require_scb3 and not scb3) else 'PASS',
                    samples=rows,scb4_window=cc,scb3_after_write=scb3,fresh_window=fresh,errors=errors,pcs=dict(pcs))
    except (OSError,ValueError,TypeError,csv.Error,KeyError) as exc:
        return dict(status='INCOMPLETE',reason=str(exc))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('log',type=Path);p.add_argument('trace',type=Path)
    p.add_argument('--require-cc',action='store_true');p.add_argument('--require-scb3',action='store_true');p.add_argument('--out',type=Path)
    a=p.parse_args();r=analyze(a.log,a.trace,require_cc=a.require_cc,require_scb3=a.require_scb3)
    rendered=json.dumps(r,indent=2)+'\n'
    if a.out:a.out.write_text(rendered)
    print(rendered,end='')
    return int(r['status']!='PASS')

if __name__=='__main__':raise SystemExit(main())

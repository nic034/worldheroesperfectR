#!/usr/bin/env python3
"""Verify a local deathmatch_visual_probe run against its own output MAME ZIP or NEO image.
No palette bytes or captured images are emitted. This checks first-fight
palette integrity, not a complete graphics or raster release qualification.
"""
import argparse
import csv
import json
from pathlib import Path
import re
import struct
import sys
from zipfile import ZipFile


def rows(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def word_swap(b):
    out = bytearray(b); out[0::2], out[1::2] = b[1::2], b[0::2]; return out


def verify(rom, run, stage, frames):
    # The actual active bank is recorded by the input harness. The stage palette
    # descriptor supplies the actual source index and destination range.
    log = (run/'run.log').read_text()
    m = re.search(r'FIGHT f=(\d+) bank=(\d+) fighter=(\d+) opponent=(\d+)',log)
    if m is None:
        raise ValueError(f'No fight proof: {run}')
    start, bank, fighter, opponent = map(int,m.groups())
    if not 2 <= bank <= 6 or not 0x15 <= stage <= 0x1c:
        raise ValueError('Not a compact active Death Match stage')
    if 'stage=' in log and f'stage={stage:02x}' not in log:
        raise ValueError('Stage does not match expected stage')
    if rom.suffix.lower()=='.neo':
        # The C32 overlay changes P2, including some unused palette-table
        # gap bytes. Compare against the actual loaded layout, not standard.
        with rom.open('rb') as f:
            if f.read(3)!=b'NEO': raise ValueError('Not a NEO image')
            f.seek(4096);p1=word_swap(f.read(0x200000));p2=word_swap(f.read(0x600000))
    else:
        with ZipFile(rom) as z:
            p1=word_swap(z.read('whpr-p1.p1')); p2=word_swap(z.read('whpr-p2.p2'))
    if len(p1)!=0x200000 or len(p2)!=0x600000: raise ValueError('Not an 8 MiB compact P-ROM layout')
    addr=struct.unpack_from('>I',p1,0x17774+4*stage)[0]
    if not 0x200000 <= addr <= 0x2fffff-17:
        raise ValueError('Palette descriptor out of bank')
    bank_offset=(bank-1)*0x100000
    table=struct.unpack_from('>9H',p2,bank_offset+addr-0x200000)
    if table[6:] not in ((0xc0,0x400,64),(0xc0,0x440,64)):
        raise ValueError('Unexpected palette descriptor')
    offset=bank_offset+0xf7800+(table[7]-0x400)*32
    r=rows(run/'frames.csv'); init=rows(run/'palette_initial.csv'); changes=rows(run/'palette.csv')
    if len(r)!=frames or len(init)!=768 or [int(x['active']) for x in r]!=list(range(1,frames+1)):
        raise ValueError('Incomplete frame / palette evidence')
    if 'nonblack_top_frames='+str(frames) not in log or any(int(x['top_palette_bank'])!=1 or int(x['top_bank_changes'])!=0 for x in r):
        raise ValueError('Unqualified render / palette bank')
    if 'palette_trace_overflow_frames=' in log and 'palette_trace_overflow_frames=0' not in log:
        raise ValueError('Palette writer trace overflow')
    pal={(int(x['bank']),int(x['entry'])):int(x['value']) for x in init}
    if len(pal)!=768:
        raise ValueError('Duplicate palette sample')
    mismatches=[]
    for i in range(24):
        for j in range(1,16):  # entry 0 is transparent
            expected=struct.unpack_from('>H',p2,offset+32*i+2*j)[0]
            if pal[1,0xc00+16*i+j]!=expected:
                mismatches.append(0xc0+i)
    trace=rows(run/'pal_trace.csv')
    native=sum(x['pc']=='011216' and int(x['frame'])>=start for x in trace)
    xspan=max(int(x['top_x_span']) for x in r)
    return {'stage':f'{stage:02x}','bank':bank,'fighter':fighter,'opponent':opponent,'frames':len(r),
            'initial_nontransparent_slots_checked':360,'initial_mismatches':len(mismatches),
            'mismatched_slots':[f'{i:02x}' for i in sorted(set(mismatches))],
            'palette_word_changes':len(changes),'native_writer_words_observed':native,
            'top_scb4_span_px':xspan,'wide_backdrop_frames':sum(int(x['top_backdrop_run'])>=100 for x in r),
            'pass':not mismatches and not changes and not native and xspan<=8}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--rom',required=True,type=Path);p.add_argument('--run',required=True,type=Path)
    p.add_argument('--stage',required=True,type=lambda s:int(s,16));p.add_argument('--frames',type=int,default=720)
    a=p.parse_args(); result=verify(a.rom,a.run,a.stage,a.frames);print(json.dumps(result,indent=2)); return 0 if result['pass'] else 1


if __name__=='__main__': sys.exit(main())

#!/usr/bin/env python3
"""Pixel oracle for original synthetic same-byte sprite reuse on both profiles."""
import argparse
import concurrent.futures
import json
from pathlib import Path
import subprocess

from roster_flip_bench import run, original, compile_frames, compile_frames_with_flips, orient_tile
from roster_emulator_bench import _program, write_cartridge, require
from fighter_tile_reuse import TileGrant,plan_tiles,digest
from tiles import encode_tile


def fixture(out,mode):
    a=original()
    b=[[(value%15)+1 for value in row] for row in a]
    frames={str(i):orient_tile(a if mode=='all' or i<2 else b,i) for i in range(4)}
    exact=compile_frames(frames)
    atlas=compile_frames_with_flips(frames)
    require(len(exact.tiles)==4 and len(atlas.tiles)==(1 if mode=='all' else 2),'invalid synthetic motif')
    standard=bytearray(0x100000)
    for i,raw in enumerate(exact.tiles,1):
        standard[i*128:(i+1)*128]=raw
    encode_tile(standard,10,orient_tile(a,3))
    standard=bytes(standard)
    def grant(a,b,kind):
        return TileGrant(a,b,kind,digest(standard),digest(standard),digest(b'original synthetic grant'))
    grants=(grant(10,11,'reuse'),)
    if mode=='mixed':
        grants+=(grant(20,21,'write'),)
    plan=plan_tiles(atlas,standard,standard,grants)
    require(len(plan.reused)==1 and len(plan.writes)==(0 if mode=='all' else 1),'unexpected allocation')
    ex=exact.references(range(1,5))
    co=plan.scb1_words(1)
    rows=[(ex[str(i)][0],0x100,*co[str(i)][0]) for i in range(4)]
    gfx=bytearray(standard)
    for index,data in plan.writes:
        gfx[index*128:(index+1)*128]=data
    require(gfx[10*128:11*128]==standard[10*128:11*128],'immutable tile changed')
    program=bytearray(_program());program[0x180:0x190]=b'FLIP-DIAG-2026!!'
    write_cartridge(out,program,sprites=bytes(gfx))
    (out/'tiles.txt').write_text(''.join(f'{a} {b} {c} {d}\n' for a,b,c,d in rows))
    return {'mode':mode,'exact_bytes':128*len(exact.tiles),
            'flip_atlas_bytes':128*len(atlas.tiles),'new_write_bytes':128*len(plan.writes),
            'immutable_common_tiles':len(plan.reused),'activation_allowed':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mame',required=True)
    p.add_argument('--bios-dir',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    def job(task):
        profile,mode=task
        path=(args.out/(profile.replace(':','-')+'-'+mode)).resolve()
        m=fixture(path,mode)
        r=run(profile,path,args.mame,args.bios_dir.resolve())
        # Report only the original diagnostic metrics; BIOS fingerprints stay local.
        r.pop('bios_sha256',None)
        print(profile,mode,m['new_write_bytes'],'PASS',flush=True)
        return {'fixture':m,'result':r}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(job,[(p,m) for p in ('aes:unibios40','neogeo:euro') for m in ('all','mixed')]))
    (args.out/'report.json').write_text(json.dumps({'status':'PASS_ORIGINAL_REUSE_ONLY','profiles':results,
        'mame':subprocess.check_output([args.mame,'-version'],text=True).strip(),
        'production_rom_written':False,'activation_allowed':False},indent=2)+'\n')


if __name__=='__main__':main()

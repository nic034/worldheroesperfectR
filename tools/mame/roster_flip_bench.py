#!/usr/bin/env python3
"""Compare original synthetic exact vs flip-deduplicated sprites in MAME."""
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

from roster_emulator_bench import _program, write_cartridge, require, sha, CARTRIDGE
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'art'))
from fighter_tiles import compile_frames, compile_frames_with_flips, orient_tile


def original():
    return [[(x*3+y*5+x*y)%15+1 for x in range(16)] for y in range(16)]


def fixture(out):
    frames={str(i):orient_tile(original(),i) for i in range(4)}
    exact,compact=compile_frames(frames),compile_frames_with_flips(frames)
    require(len(exact.tiles)==4 and len(compact.tiles)==1,'fixture not asymmetric')
    gfx=bytearray(0x100000)
    for t,b in enumerate((*exact.tiles,*compact.tiles),1):
        gfx[t*128:(t+1)*128]=b
    program=bytearray(_program())
    program[0x180:0x190]=b'FLIP-DIAG-2026!!'
    require(len(program)==0x800000,'wrong diagnostic program size')
    sh=write_cartridge(out,program,sprites=bytes(gfx))
    ex={name:cells[0] for name,cells in exact.references(range(1,5)).items()}
    co={name:cells[0] for name,cells in compact.scb1_words([5],1).items()}
    rows=[(ex[str(i)],0x100,*co[str(i)]) for i in range(4)]
    (out/'tiles.txt').write_text(''.join(f'{a} {b} {c} {d}\n' for a,b,c,d in rows))
    return {'fixture_sha256':sh,'exact_tiles':4,'compact_tiles':1,'rows':rows}


def run(profile, out, mame, bios):
    system,bios_name=profile.split(':')
    shutil.copyfile(bios/(system+'.zip'),out/'roms'/(system+'.zip'))
    cmd=[mame,system,'-bios',bios_name,*(['-cart',CARTRIDGE] if system=='aes' else [CARTRIDGE]),
         '-rompath',str(out/'roms'),'-hashpath',str(out/'hash'),'-noreadconfig','-noautosave',
         '-skip_gameinfo','-video','none','-sound','none','-nothrottle','-autoboot_delay','0',
         '-seconds_to_run','45','-autoboot_script',str(Path(__file__).with_name('roster_flip_bench.lua').resolve())]
    env=dict(os.environ,WHPR_FLIP_DIR=str(out))
    with tempfile.TemporaryDirectory(prefix='roster-flip-mame-') as cwd:
        r=subprocess.run(cmd,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=120)
    (out/'mame.log').write_text(r.stdout)
    lines=[line for line in r.stdout.splitlines() if line.startswith('FLIP_RESULT ')]
    require(r.returncode==0 and len(lines)==1,'missing emulator result: '+r.stdout[-3000:])
    result=json.loads(lines[0].removeprefix('FLIP_RESULT '))
    require(result['exact_vs_compact_different_pixels']==0 and result['negative_different_pixels']>0
            and result['unique_colors']>=4 and result['non_background_pixels']>=1024 and
            result['stable_exact'] and result['stable_compact'],'pixel oracle failed')
    return {'profile':profile,'bios_sha256':sha((bios/(system+'.zip')).read_bytes()),**result}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mame',required=True)
    p.add_argument('--bios-dir',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    results=[]
    for profile in ('aes:unibios40','neogeo:euro'):
        path=(a.out/profile.replace(':','-')).resolve()
        manifest=fixture(path)
        outcome=run(profile,path,a.mame,a.bios_dir.resolve())
        results.append({'fixture':manifest,'result':outcome})
        print(profile,outcome,flush=True)
    (a.out/'report.json').write_text(json.dumps({'status':'PASS_SYNTHETIC_RENDERING_ONLY',
        'profiles':results,'commercial_assets_used':False,'production_rom_written':False},indent=2)+'\n')


if __name__=='__main__':main()

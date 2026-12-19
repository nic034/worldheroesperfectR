#!/usr/bin/env python3
"""Measure a lossless original alternate state-value decoder on MAME.

Only synthetic rows are tested. No game ROM, character assets, producer
routing, or production performance is claimed or written.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import struct
import subprocess
from roster_emulator_bench import (ENTRY, MAIL, STACK, PASS, FAIL, _program,
                                   assemble, write_cartridge, run_mame, require, sha)
from roster_state_compaction import (encode, synthetic_row, decoder_assembly,
                                     plain_assembly, budget, fixed_screen_capacities)
from roster_capacity_gate import can_pack

TABLE = 0x10000
DATA = 0x60000
HELPER = 0xa0000
RECORD = struct.Struct('>IIIHH')
COUNTS = (1,16,17,64,96,128,160,192,256)
D_SENTINELS = {r:0xDA000000+r*0x111111 for r in range(2,7)}
A_SENTINELS = {r:0xB00000+r*0x1010 for r in range(1,6)}


def bases(n, nibble, page_entries, origin):
    return ((origin,) if nibble else (origin,origin+0x200)), tuple(
        origin+0x400+i*0x100 for i in range((n+page_entries-1)//page_entries))


def code_size_model(binutils):
    """Absolute-long table locations and fixed branch widths: size depends on page count."""
    sizes = {}
    for nibble in (True,False):
        for pages in range(1,17):
            n = pages*16 if not nibble else 16
            if nibble and pages>1:
                break  # nibble can always use one page
            index, dictionary = bases(n,nibble,16,DATA)
            code,_ = assemble(decoder_assembly(n,nibble,16,index,dictionary),binutils)
            sizes[nibble,pages]=len(code)
    return sizes


def sweep(binutils):
    """All 1..256 dictionary sizes, every page length 16..60, exact packing."""
    sizes = code_size_model(binutils)
    rows = []
    capacities = fixed_screen_capacities()
    for n in range(1,257):
        row = encode(synthetic_row(n))
        options = []
        for page in range(16,61):
            pages = (n+page-1)//page
            size = sizes[row.nibble,pages]
            blocks = [*(len(p) for p in row.index_pages()),*(len(p) for p in row.pages(page)),size]
            options.append((not can_pack(blocks,capacities),sum(blocks),pages,-page,page,size))
        _,_,_,_,page,size = min(options)
        result = budget(row,page,size)
        rows.append(result)
    return rows


def records(row):
    # All states + all CCR values at the boundary of both index pages and at
    # dictionary transitions; high D0 word deliberately nonzero.
    cases = [(i,i&31) for i in range(384)]
    cases += [(i,ccr) for i in (0,1,15,16,63,64,127,128,191,192,255,256,382,383)
              for ccr in range(32)]
    cases += [(i,ccr) for i in (384,0x7fff,0x8000,0xffff) for ccr in range(32)]
    out = bytearray()
    for i,ccr in cases:
        c,p = (row.classes[i],row.pointers[i]) if i<384 else (0xffffffff,0)
        out += RECORD.pack(0xCAB00000|i,c,p,0x2700|ccr,0)
    return out, len(cases)


def runner(groups):
    lines=['.text','.globl _start','_start:', 'move.w #0x2700,%sr',
           f'movea.l #0x{STACK:x},%sp','move.b #0,0x3a0013','move.w #0,0x3c0006',
           'move.w #7,0x3c000c','move.b #0,0x300001',f'lea 0x{MAIL:x},%a0',
           'moveq #31,%d0','clear:','clr.l (%a0)+','dbra %d0,clear',f'move.l #0x52554e31,0x{MAIL:x}']
    for group,g in enumerate(groups,1):
        lines += [f'move.l #{group},0x{MAIL+8:x}',f'lea 0x{g["record_base"]:x},%a6',
                  f'move.w #{g["cases"]-1},%d7',f'group_{group}:',
                  f'move.l %a6,0x{MAIL+0x20:x}',f'move.w %d7,0x{MAIL+0x24:x}',
                  'move.l (%a6),%d0']
        lines += [f'move.l #0x{v:x},%d{r}' for r,v in D_SENTINELS.items()]
        lines += [f'movea.l #0x{v:x},%a{r}' for r,v in A_SENTINELS.items()]
        lines += ['move.w 12(%a6),%sr',f'group_{group}_enter:',f'jsr 0x{g["helper"]:x}',
                  f'group_{group}_leave:',f'move.w %sr,0x{MAIL+0x14:x}',
                  f'move.l %d1,0x{MAIL+16:x}',f'move.l %a0,0x{MAIL+24:x}',
                  f'cmpa.l 0x{MAIL+0x20:x},%a6','bne.w failure',
                  f'cmp.w 0x{MAIL+0x24:x},%d7','bne.w failure',
                  f'cmpa.l #0x{STACK:x},%sp','bne.w failure',
                  'cmp.l (%a6),%d0','bne.w failure',
                  'cmp.l 4(%a6),%d1','bne.w failure',
                  'cmpa.l 8(%a6),%a0','bne.w failure',
                  'move.w 12(%a6),%d1',f'cmp.w 0x{MAIL+0x14:x},%d1','bne.w failure']
        for r,v in D_SENTINELS.items():
            lines += [f'cmpi.l #0x{v:x},%d{r}','bne.w failure']
        for r,v in A_SENTINELS.items():
            lines += [f'cmpa.l #0x{v:x},%a{r}','bne.w failure']
        lines += [f'addq.l #1,0x{MAIL+4:x}',f'addq.l #1,0x{MAIL+0x30+(group-1)*4:x}',
                  'move.b #0,0x300001',f'lea {RECORD.size}(%a6),%a6',f'dbra %d7,group_{group}']
    lines += [f'move.l #0x{PASS:x},0x{MAIL:x}','bra.s idle','failure:',f'move.l #1,0x{MAIL+12:x}',
              f'move.l #0x{FAIL:x},0x{MAIL:x}','idle:','move.b #0,0x300001','bra.s idle']
    return '\n'.join(lines)+'\n'


def build(output,binutils,screen,negative=False):
    program=bytearray(_program())
    program[0x180:0x190]=b'ROSTER-DIAG-2026'
    groups=[]
    cursor=TABLE
    max_fit=max(x['distinct_descriptors'] for x in screen if x['geometric_fit_reported_subset'])
    cases=[('plain',96)]+[('packed',n) for n in sorted(set((*COUNTS,max_fit)))]
    for group,(kind,n) in enumerate(cases,1):
        row=synthetic_row(n)
        origin=DATA+(group-1)*0x2000
        helper=HELPER+(group-1)*0x200
        if kind=='plain':
            code,_=assemble(plain_assembly(origin,origin+0x200),binutils)
            program[origin:origin+384]=row.class_bytes()
            program[origin+0x200:origin+0x200+1536]=row.pointer_bytes()
            info={'data_bytes':1920,'decoder_bytes':len(code),'total_bytes':1920+len(code)}
        else:
            packed=encode(row)
            target=screen[n-1]
            page=target['page_entries']
            ix,db=bases(n,packed.nibble,page,origin)
            code,_=assemble(decoder_assembly(n,packed.nibble,page,ix,db),binutils)
            require(len(code)==target['decoder_bytes'],'actual assembled size differs from sweep')
            for base,data in zip(ix,packed.index_pages()):
                program[base:base+len(data)]=data
            for base,data in zip(db,packed.pages(page)):
                program[base:base+len(data)]=data
            info=target
            if negative and n==64:
                program[ix[0]]=255 # out-of-dictionary ID; expect invalid sentinel, not successful data
        require(len(code)<=0x200,'overlapping helpers')
        program[helper:helper+len(code)]=code
        data,count=records(row)
        require(cursor+len(data)<DATA,'test tables overlap payload')
        program[cursor:cursor+len(data)]=data
        groups.append({'kind':kind,'n':n,'record_base':cursor,'helper':helper,'cases':count,**info})
        cursor+=len(data)
    asm=runner(groups)
    code,symbols=assemble(asm,binutils)
    require(ENTRY+len(code)<TABLE,'runner overlaps records')
    program[ENTRY:ENTRY+len(code)]=code
    timings=[]
    if not negative:
        for i,g in enumerate(groups,1):
            # Sample both index pages and the last dictionary ID as well.
            # The debugger breakpoints use the distinct case-record address.
            for index in sorted({0,191,192,g['n']-1,383}):
                timings.append({'group':i,'kind':f'{g["kind"]}-{g["n"]}-state-{index}',
                                'sample':len(timings)+1,
                                'enter':ENTRY+symbols[f'group_{i}_enter'],
                                'leave':ENTRY+symbols[f'group_{i}_leave'],
                                'first_record':g['record_base']+index*RECORD.size})
    zip_hash=write_cartridge(output,program)
    (output/'runner.s').write_text(asm)
    return {'fixture_sha256':zip_hash,'program_sha256':sha(program),
            'groups':groups,'negative':negative,'timing_points':timings}


def qualify(manifest,result):
    groups=manifest['groups']
    if manifest['negative']:
        end=next(i for i,g in enumerate(groups) if g['kind']=='packed' and g['n']==64)
    else:
        end=len(groups)
    counts=[g['cases'] for g in groups[:end]]+[0]*(16-end)
    require(result['magic']==(FAIL if manifest['negative'] else PASS) and
            result['failure']==(1 if manifest['negative'] else 0) and
            result['group']==(end+1 if manifest['negative'] else end) and
            result['completed']==sum(counts) and result['group_counts']==counts,
            'CPU outcome or case count differs from independent oracle')
    if manifest['negative']:
        require(result['d0']==0xffffffff and result['base']==0,'invalid dictionary ID did not return exact sentinel')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mame',required=True)
    parser.add_argument('--binutils-prefix',default='m68k-linux-gnu-')
    parser.add_argument('--bios-dir',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    screen=sweep(args.binutils_prefix)
    (args.out/'sweep.json').write_text(json.dumps(screen,indent=2)+'\n')
    print('max fitting dictionary size in candidate-only subset:',max(x['distinct_descriptors'] for x in screen if x['geometric_fit_reported_subset']),flush=True)
    reports=[]
    for profile in ('aes:unibios40','neogeo:euro'):
        for negative in (False,True):
            out=args.out/(profile.replace(':','-')+('-negative' if negative else '-positive'))
            manifest=build(out,args.binutils_prefix,screen,negative)
            result=run_mame(args.mame,profile,out.resolve(),args.bios_dir.resolve(),120,manifest['timing_points'])
            qualify(manifest,result)
            reports.append({'profile':profile,'manifest':manifest,'cpu_result':result})
            print(profile,'negative' if negative else 'positive',result['completed'],'PASS',flush=True)
    report={'status':'PASS_SYNTHETIC_VALUE_ABI_ONLY','emulator':subprocess.check_output([args.mame,'-version'],text=True).strip(),
            'sweep':screen,'profiles':reports,'production_rom_written':False,'ownership_proven':False,
            'gameplay_tested':False,'activation_allowed':False,'native_route_modified':False}
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()

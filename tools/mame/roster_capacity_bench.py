#!/usr/bin/env python3
"""Exercise original synthetic 8 MiB cartridge reservations on MAME AES/MVS.

This is not a game image or proof of ownership. The known-minimum blocks are
synthetic words with guard words at both ends, read by an actual MC68000.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import struct
import subprocess

from roster_emulator_bench import (ENTRY, MAIL, STACK, PASS, FAIL, _program,
                                   assemble, write_cartridge, run_mame, require, sha)
from roster_capacity_gate import BANK_MINIMUM, FIXED_MINIMUM, COMBAT_WINDOWS, Span, physical_program_span

FIXED_STARTS = (0x90002, 0x92002, 0x94002, 0x96002, 0x100000-2-FIXED_MINIMUM[-1])
BANK_STARTS = (0x200206, *(0x220002+i*0x400 for i in range(9)),
               0x2f7800-2-BANK_MINIMUM[-1])
ORDER = (None, *range(7), *reversed(range(7)))


def spans(selector):
    if selector is None:
        return tuple(Span('fixed',a,a+n,f'fixed{i}') for i,(a,n) in
                     enumerate(zip(FIXED_STARTS,FIXED_MINIMUM)))
    if selector == 1:  # excluded from combat; independent sentinel for alias detection
        return (Span('bank1',BANK_STARTS[0],BANK_STARTS[0]+2,'selector sentinel'),)
    require(selector in COMBAT_WINDOWS,'unexpected selector')
    return tuple(Span(f'bank{selector}',a,a+n,f'row{i}') for i,(a,n) in
                 enumerate(zip(BANK_STARTS,BANK_MINIMUM)))


def seed(selector, index):
    return 0x1000 + (0 if selector is None else selector+1)*0x1000 + index*0x100


def physical(span):
    if span.region == 'bank1':
        return span.start, span.end  # CPU window 2 MiB -> physical 2 MiB
    return physical_program_span(span)


def install(program):
    for selector in (None,*range(7)):
        guarded = []
        for i,s in enumerate(spans(selector)):
            a,b = physical(s)
            require(0 <= a-2 < b+2 <= len(program),'synthetic reservation overflow')
            require(not any(a-2<d and c<b+2 for c,d in guarded),'synthetic reservation overlap')
            guarded.append((a-2,b+2))
            # Leading guard, every payload word, then trailing guard.
            for j,offset in enumerate(range(a-2,b+2,2)):
                struct.pack_into('>H',program,offset,seed(selector,i)+j)


def source(wrong_bank=False):
    lines = ['.text','.globl _start','_start:', 'move.w #0x2700,%sr',
             f'movea.l #0x{STACK:x},%sp','move.b #0,0x3a0013',
             'move.w #0,0x3c0006','move.w #7,0x3c000c','move.b #0,0x300001',
             f'lea 0x{MAIL:x},%a0','moveq #31,%d0','clear:',
             'clr.l (%a0)+','dbra %d0,clear',f'move.l #0x52554e31,0x{MAIL:x}']
    counts = []
    for group,selector in enumerate(ORDER,1):
        lines += [f'move.l #{group},0x{MAIL+8:x}']
        if selector is not None:
            value = 1 if wrong_bank and group == 2 else selector
            lines += [f'move.w #{value},0x2ffff0']
        count = 0
        for i,s in enumerate(spans(selector)):
            words = (s.end-s.start)//2+2
            count += words
            label = f'check_{group}_{i}'
            lines += [f'lea 0x{s.start-2:x},%a0',f'move.w #{seed(selector,i)},%d1',
                      f'move.w #{words-1},%d7',f'{label}:','cmp.w (%a0)+,%d1',
                      'bne.w failure',f'addq.l #1,0x{MAIL+4:x}',
                      f'addq.l #1,0x{MAIL+0x30+(group-1)*4:x}',
                      'addq.w #1,%d1','move.b #0,0x300001',f'dbra %d7,{label}']
        counts.append(count)
    lines += [f'move.l #0x{PASS:x},0x{MAIL:x}','bra.s idle','failure:',
              f'move.l #1,0x{MAIL+12:x}',f'move.l #0x{FAIL:x},0x{MAIL:x}',
              'idle:','move.b #0,0x300001','bra.s idle']
    return '\n'.join(lines)+'\n', counts


def build(path,binutils,mode):
    program = bytearray(_program())
    program[0x180:0x190] = b'ROSTER-DIAG-2026'
    install(program)
    asm,counts = source(mode=='wrong_bank')
    if mode=='bad_guard':
        # Only the very first leading guard is corrupted, not its oracle.
        program[FIXED_STARTS[0]-2] ^= 0x80
    elif mode=='bad_tail':
        _, end = physical(spans(0)[-1])
        program[end] ^= 0x80  # trailing guard, just below the protected bank tail
    runner,_ = assemble(asm,binutils)
    require(ENTRY+len(runner)<FIXED_STARTS[0]-2,'runner overlap')
    program[ENTRY:ENTRY+len(runner)] = runner
    fingerprint = write_cartridge(path,program)
    (path/'runner.s').write_text(asm)
    return {'mode':mode,'fixture_sha256':fingerprint,'program_sha256':sha(program),
            'program_bytes':len(program),'expected_counts':counts}


def qualify(manifest, result):
    counts = manifest['expected_counts']
    mode = manifest['mode']
    good = mode=='positive'
    prefix = len(counts) if good else (1 if mode=='wrong_bank' else 0)
    if mode=='bad_tail':
        prefix = 1
    expected = counts[:prefix]+[0]*(16-prefix)
    if mode=='bad_tail':
        expected[1] = counts[1]-1
    require(result['magic']==(PASS if good else FAIL) and
            result['failure']==(0 if good else 1) and
            result['group']==(len(counts) if good else prefix+1) and
            result['completed']==sum(expected) and result['group_counts']==expected,
            'unexpected CPU result')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mame',required=True)
    parser.add_argument('--binutils-prefix',default='m68k-linux-gnu-')
    parser.add_argument('--bios-dir',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    results = []
    for profile in ('aes:unibios40','neogeo:euro'):
        for mode in ('positive','bad_guard','bad_tail','wrong_bank'):
            out = args.out/(profile.replace(':','-')+'-'+mode)
            manifest = build(out,args.binutils_prefix,mode)
            result = run_mame(args.mame,profile,out.resolve(),args.bios_dir.resolve(),120)
            qualify(manifest,result)
            results.append({'profile':profile,**manifest,'cpu_result':result})
            print(profile,mode,result['completed'],'PASS',flush=True)
    report = {'status':'PASS_SYNTHETIC_8MIB_PROGRAM_ONLY','profiles':results,
              'emulator': subprocess.check_output([args.mame,'-version'],text=True).strip(),
              'actual_game_tested':False,'sprite_rendering_tested':False,'ownership_proven':False,'production_rom_written':False}
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__ == '__main__':
    main()

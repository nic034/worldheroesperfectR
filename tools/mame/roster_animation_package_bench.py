#!/usr/bin/env python3
"""Exercise the joint animation placement in an original synthetic cartridge.

No commercial game data, native script ABI or production activation.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
from pathlib import Path
import struct
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'build'))

from roster_animation_codec import Animation, State, Cue, Command
from roster_animation_bench import cases, runner as vm_runner, RECORD, TABLE
from roster_extension_package import (AnimationBundle, Grant, block, prepare_package, sha)
from roster_extension_package_bench import (build_inputs, install_synthetic, oracle,
        runner as package_runner, qualify as package_qualify, EVIDENCE_SHA, SPRITES)
from roster_capacity_gate import Span, COMBAT_WINDOWS, physical_program_span
from roster_emulator_bench import ENTRY, PASS, FAIL, _program, assemble, write_cartridge, run_mame, require


def attach_animation(inputs, *, commands=True):
    """Original logical pose/attack data and deliberately fragmented grants."""
    cues=tuple(Cue(1+i%3,i%8,i%2,i%8 if i%2 else 255) for i in range(12))
    states=(State((Cue(3,0,0),),0),)+tuple(State((c,cues[(i+1)%12]),0)
                                            for i,c in enumerate(cues))
    rules=tuple(Command(0,i+1,i+1) for i in range(12))
    if not commands:
        states=(states[0],)
        rules=()
    a=Animation(states,rules,8,2,8)
    bundle=AnimationBundle(a,tuple(f'{i}-{f}' for i in range(2) for f in range(4)),
                           ('body-marker-0','body-marker-1'))
    grants=list(inputs['grants']); auxiliary=[]
    for n in COMBAT_WINDOWS:
        where=f'bank{n}'; digest=sha(inputs['sources'][where])
        # Exact common capacity is deliberately fragmented: 280 + 120 + 64.
        # All are reservations on an original diagnostic image, not WHPR.
        for j,(start,length) in enumerate(((0x280000,280),(0x281000,120),(0x282000,64))):
            grants.append(Grant(Span(where,start,start+length,f'animation-space-{j}'),
                                'animation',digest,EVIDENCE_SHA))
        for i in range(2):
            marker=block(f'body-marker-{i}','body_collision_data',where,0x283000+4*i,
                         struct.pack('>HH',0xcafe,i))
            auxiliary.append(marker)
            grants.append(Grant(marker.span,marker.purpose,digest,EVIDENCE_SHA))
    return dict(inputs,animation=bundle,grants=tuple(grants),auxiliary=tuple(auxiliary))


def build(output,binutils,mode):
    program=bytearray(_program());program[0x180:0x190]=b'ROSTER-DIAG-2026'
    inputs=attach_animation(build_inputs(program,binutils),commands=mode!='empty')
    package=prepare_package(**inputs)
    gfx=bytearray(SPRITES)
    install_synthetic(program,gfx,package)
    report=package.report['animation_vm']; origins=report['placement']
    helper=origins['animation-helper']
    negative=None
    if mode=='package':
        group_records=oracle(program,inputs)
        source=package_runner(group_records,False)
        groups=[g['cases'] for g in group_records]
    else:
        a=inputs['animation'].animation
        valid,invalid,chain=cases(a)
        # One complete standalone group, then a stateful carried-cursor run.
        data=b''.join(valid+invalid); trace=b''.join(chain)
        require(TABLE+len(data)+len(trace)<0x90000,'animation oracle overlaps fixed payload')
        program[TABLE:TABLE+len(data)]=data
        program[TABLE+len(data):TABLE+len(data)+len(trace)]=trace
        group_records=[g for n in COMBAT_WINDOWS for g in (
            (TABLE,len(valid)+len(invalid),False,n),(TABLE+len(data),len(chain),True,n))]
        groups=[g[1] for g in group_records]
        if mode=='bad_command':
            target=origins['animation-commands']+2
            physical,_=physical_program_span(Span('bank0',target-2,target+2,'negative'))
            require(program[physical:physical+4]==bytes((0,1,1,0)),'expected first original event rule')
            program[physical+2]=0
            negative=next(i for i,row in enumerate(valid)
                          if RECORD.unpack(row)[:4]==(0,0,0,1))
        fighters=[20]*len(group_records)
        if mode=='wrong_fighter':
            # Valid cursor/event, but an invalid extension fighter ID. Verify
            # no command or timeline state is consumed and the cue is invalid.
            wrong=b''.join(RECORD.pack(0,0,0,e,0,0,0,0xffffffff,0) for e in (0,1,255))
            program[TABLE:TABLE+len(wrong)]=wrong
            group_records=[(TABLE,3,False,n) for n in COMBAT_WINDOWS for _ in range(2)]
            groups=[g[1] for g in group_records]
            fighters=[0,1,2,7,10,17,18,19,21,65535,0x10014,0xffffffff]
        source=vm_runner(group_records,helper,strict=True,fighter_ids=fighters)
    code,labels=assemble(source,binutils)
    require(ENTRY+len(code)<TABLE,'runner overlaps oracle')
    program[ENTRY:ENTRY+len(code)]=code
    fingerprint=write_cartridge(output,program,sprites=bytes(gfx))
    timing=[] if mode in ('package','bad_command') else [
        {'sample':i,'group':i,'kind':('carried_first_tick' if i==2 and mode!='wrong_fighter' else 'first_tick'),
         'enter':ENTRY+labels[f'group_{i}_enter'],'leave':ENTRY+labels[f'group_{i}_leave'],
         'first_record':group_records[i-1][0]} for i in (1,2)]
    return {'mode':mode,'case_counts':groups,'negative_first_case':negative,
            'package_bytes':package.report['total_payload_bytes'],'animation_vm':report,'timing_points':timing,
            'used_bytes_by_region':package.report['bytes_by_region'],
            'reserved_bytes_by_region':package.report['reserved_bytes_by_region'],
            'unused_reserved_bytes':package.report['unused_reserved_bytes'],
            'fixture_sha256':fingerprint,'program_sha256':sha(program),
            'activation_allowed':False,'ownership_verified':False,
            **({'groups':group_records} if mode=='package' else {})}


def qualify(manifest,result):
    if manifest['mode']=='package':
        package_qualify(dict(manifest,mode='positive'),result)
        return
    negative=manifest['negative_first_case']
    if negative is not None:
        counts=[negative]+[0]*15
        require(result['magic']==FAIL and result['failure']==2 and result['group']==1
                and result['completed']==negative and result['group_counts']==counts,
                'wrong command was not rejected at the expected case')
    else:
        counts=manifest['case_counts']; expected=counts+[0]*(16-len(counts))
        require(result['magic']==PASS and result['failure']==0 and result['group']==len(counts)
                and result['completed']==sum(counts) and result['group_counts']==expected,
                'incomplete joint animation package CPU replay')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mame',required=True)
    parser.add_argument('--binutils-prefix',default='m68k-linux-gnu-')
    parser.add_argument('--bios-dir',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    def job(task):
        profile,mode=task
        path=args.out/(profile.replace(':','-')+'-'+mode)
        manifest=build(path,args.binutils_prefix,mode)
        result=run_mame(args.mame,profile,path.resolve(),args.bios_dir.resolve(),120,manifest['timing_points'])
        qualify(manifest,result)
        print(profile,mode,result['completed'],'PASS',flush=True)
        return {'profile':profile,'manifest':manifest,'cpu_result':result}
    tasks=[(p,m) for p in ('aes:unibios40','neogeo:euro')
                  for m in ('vm','package','empty','bad_command','wrong_fighter')]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(job,tasks))
    report={'status':'PASS_ORIGINAL_JOINT_ANIMATION_PACKAGE_ONLY',
            'emulator':subprocess.check_output([args.mame,'-version'],text=True).strip(),
            'results':results,'actual_game_tested':False,'activation_allowed':False,
            'production_rom_written':False}
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()

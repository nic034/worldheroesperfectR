#!/usr/bin/env python3
"""Execute original animation VM ticks in an original MAME test cartridge.

No commercial character, graphics, native game scripts or gameplay are used.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import struct
import subprocess

from roster_emulator_bench import (ENTRY, MAIL, STACK, PASS, FAIL, _program,
                                   assemble, write_cartridge, run_mame, require)
from roster_animation_codec import Animation, State, Cue, Command, encode, tick, assembly
from roster_extension_package import sha
from roster_capacity_gate import COMBAT_WINDOWS, MIB, can_pack, load_evidence, pair, PROTECTED_RANGES, BANK_EXCLUSIONS, subtract_intervals
from roster_state_compaction import fixed_screen_capacities

TABLE=0x10000
ORIGINS=(0x90000,0x91000,0x92000,0x94000)
HELPER=0xa0000
RECORD=struct.Struct('>4H3H2xIB3x')  # input cursor/event, expected cursor/cue/carry


def fixture():
    # Entirely original logical cues. Pose and body IDs are indices, not art.
    idle=Cue(3,0,0)
    wind=Cue(2,1,1)
    strike=Cue(1,2,1,0)
    recover=Cue(4,3,0)
    states=[State((idle,),0),State((wind,strike,recover),0),
            State((strike,recover),0),State((wind,strike,recover),2),
            State((Cue(255,255,255),),0)]
    # Longer shared/partially overlapping sequences: dictionary reuse across
    # nonidentical timelines, and every state reachable from idle.
    motifs=[Cue(1+i%3,4+i,1+i%2,i%8 if i%3==0 else 255) for i in range(24)]
    for i in range(24):
        states.append(State(tuple(motifs[(i+j*3)%24] for j in range(16)),0))
    commands=[Command(0,1,1),Command(0,2,3),Command(0,3,4),Command(1,2,2),Command(4,1,0)]
    commands += [Command(0,i+4,i+5) for i in range(24)]
    return Animation(tuple(states),tuple(commands),256,256,8)


def record(a, cursor, event):
    try:
        result=tick(a,*cursor,event)
        return RECORD.pack(*cursor,event,*result,1)
    except ValueError:
        return RECORD.pack(*cursor,event,*cursor,0xffffffff,0)


def cases(a):
    # Every valid cursor, no event/each matching event/a nonmatching event.
    # Bounded by synthetic actual data, not a random sample.
    checked=[]
    for i,s in enumerate(a.states):
        events=(0,255,*[c.event for c in a.commands if c.state==i])
        for j,c in enumerate(s.cues):
            for elapsed in range(c.duration):
                for event in events:
                    checked.append(record(a,(i,j,elapsed),event))
    invalid=[((len(a.states),0,0),0),((65535,0,0),0),
             ((0,1,0),0),((0,256,0),0),((0,0,3),1),((0,0,256),1),
             ((0,0,0),256),((0,0,0),65535),((0,0,65535),0)]
    guards=[record(a,c,e) for c,e in invalid]
    # The second group really carries D0/D1/D2 across consecutive calls.
    chain=[];cursor=(0,0,0)
    for event in [1,0,0,0,0,0,0,2,0,0,0,0,0,0,3,0,0,1]+[0]*12+[5]+[0]*64:
        chain.append(record(a,cursor,event))
        cursor=tick(a,*cursor,event)[:3]
    return (checked,guards,chain)


def runner(groups,helper, *, strict=False, fighter_ids=None):
    if fighter_ids is not None:
        require(strict and len(fighter_ids)==len(groups)
                and all(type(i) is int and 0<=i<=0xffffffff for i in fighter_ids),
                'invalid guarded runner fighter IDs')
    lines=['.text','.globl _start','_start:', 'move.w #0x2700,%sr',
           f'movea.l #0x{STACK:x},%sp','move.b #0,0x3a0013','move.w #0,0x3c0006',
           'move.w #7,0x3c000c','move.b #0,0x300001',f'lea 0x{MAIL:x},%a0',
           'moveq #31,%d0','clear:','clr.l (%a0)+','dbra %d0,clear',f'move.l #0x52554e31,0x{MAIL:x}']
    if strict:
        lines += [f'movea.l #0x{0x00e10000+r*0x100:x},%a{r}' for r in range(2,6)]
    for i,(address,count,chain,selector) in enumerate(groups,1):
        lines += [f'move.l #{i},0x{MAIL+8:x}',f'lea 0x{address:x},%a6',(f'move.l #0xcafe{count-1:04x},%d7' if strict else f'move.w #{count-1},%d7')]
        if selector is not None:
            lines += [f'move.w #{selector},0x2ffff0',f'cmpi.w #0x{0xb000+selector+1:x},0x201000','bne.w fail_bank']
        if chain:lines += ['moveq #0,%d0','moveq #0,%d1','moveq #0,%d2']
        lines += [f'group_{i}:']
        if not chain: lines += ['moveq #0,%d0','move.w (%a6),%d0','moveq #0,%d1','move.w 2(%a6),%d1',
                            'moveq #0,%d2','move.w 4(%a6),%d2']
        else:lines += ['cmp.w (%a6),%d0','bne.w fail_cursor','cmp.w 2(%a6),%d1','bne.w fail_cursor',
                       'cmp.w 4(%a6),%d2','bne.w fail_cursor']
        lines += ['moveq #0,%d3','move.w 6(%a6),%d3']
        if strict:
            lines += [f'move.l %d7,0x{MAIL+0x20:x}',f'move.l %a6,0x{MAIL+0x24:x}']
        if fighter_ids is not None:
            lines += ['move.l %d7,-(%sp)',f'move.l #{fighter_ids[i-1]},%d7']
        lines += [f'group_{i}_enter:',f'jsr 0x{helper:x}',f'group_{i}_leave:',
                  'scs %d5','andi.b #1,%d5']
        if fighter_ids is not None:
            lines += [f'cmpi.l #{fighter_ids[i-1]},%d7','bne.w fail_preserved','move.l (%sp)+,%d7']
        if strict:
            lines += [f'cmp.l 0x{MAIL+0x20:x},%d7','bne.w fail_preserved',
                      f'cmpa.l 0x{MAIL+0x24:x},%a6','bne.w fail_preserved']
            for r in range(2,6):
                lines += [f'cmpa.l #0x{0x00e10000+r*0x100:x},%a{r}','bne.w fail_preserved']
        lines += ['cmp.b 20(%a6),%d5','bne.w fail_carry']
        if strict:
            for register,offset in ((0,8),(1,10),(2,12),(3,6)):
                lines += ['moveq #0,%d5',f'move.w {offset}(%a6),%d5',
                          f'cmp.l %d5,%d{register}','bne.w fail_cursor']
        else:
            lines += ['cmp.w 8(%a6),%d0','bne.w fail_cursor','cmp.w 10(%a6),%d1','bne.w fail_cursor',
                      'cmp.w 12(%a6),%d2','bne.w fail_cursor']
        lines += ['cmp.l 16(%a6),%d4','bne.w fail_cue',f'cmpa.l #0x{STACK:x},%sp','bne.w fail_stack']
        if not strict:lines += ['cmp.w 6(%a6),%d3','bne.w fail_cursor']
        lines += [f'addq.l #1,0x{MAIL+4:x}',f'addq.l #1,0x{MAIL+0x30+(i-1)*4:x}',
                  'move.b #0,0x300001',f'lea {RECORD.size}(%a6),%a6',f'dbra %d7,group_{i}']
        if strict and selector is not None:
            lines += [f'cmpi.w #0x{0xb000+selector+1:x},0x201000','bne.w fail_bank']
    lines += [f'move.l #0x{PASS:x},0x{MAIL:x}','bra.w idle']
    for n,name in enumerate(('carry','cursor','cue','stack','bank')+ (('preserved',) if strict else ()),1):
        lines += [f'fail_{name}:',f'move.l #{n},0x{MAIL+12:x}','bra.w failure']
    lines += [f'failure:',f'move.l #0x{FAIL:x},0x{MAIL:x}','idle:','move.b #0,0x300001','bra.s idle']
    return '\n'.join(lines)+'\n'


def build(output,binutils,mode,negative=False):
    a=fixture()
    banked=mode=='banked'
    packed=encode(a,indexed=mode!='inline')
    origins=tuple(x+0x200000 for x in ORIGINS) if banked else ORIGINS
    helper=HELPER+0x200000 if banked else HELPER
    # 0xa0000 + 0x200000 is still within the selected 1 MiB window.
    source=assembly(packed,*origins)
    code,_=assemble(source,binutils)
    p=bytearray(_program()); p[0x180:0x190]=b'ROSTER-DIAG-2026'
    payloads=(packed.directory,packed.commands,packed.stream,packed.dictionary,code)
    for selector in COMBAT_WINDOWS if banked else (None,):
        offset=(selector+1)*MIB-0x200000 if banked else 0
        for i,(origin,data) in enumerate(zip((*origins,helper),payloads)):
            end=(*origins,helper,0x300000 if banked else 0x100000)[i+1]
            require(origin+len(data)<=end,'compact table overlaps another region')
            p[offset+origin:offset+origin+len(data)]=data
    groups=[];cursor=TABLE; fixtures=[]
    source_groups=cases(a)
    for records in source_groups:
        data=b''.join(records)
        require(cursor+len(data)<ORIGINS[0],'oracle exceeds test table region')
        fixtures.append((cursor,len(records)));p[cursor:cursor+len(data)]=data;cursor+=len(data)
    if banked:
        # Combine valid and guard groups into a single contiguous group; each
        # bank also executes a carried-register trace. Twelve mailbox groups.
        for selector in COMBAT_WINDOWS:
            groups += [(fixtures[0][0],fixtures[0][1]+fixtures[1][1],False,selector),
                       (*fixtures[2],True,selector)]
    else:
        groups=[(*f,i==2,None) for i,f in enumerate(fixtures)]
    if negative:
        # Alter the actual idle cue's pose in installed ROM, not the oracle.
        require(mode=='indexed','negative control requires indexed fixed VM')
        first=struct.unpack_from('>H',packed.directory)[0]
        p[origins[3]+4*packed.stream[first]+1]^=1
    runner_source=runner(groups,helper)
    test_code,labels=assemble(runner_source,binutils)
    require(ENTRY+len(test_code)<TABLE,'runner overlaps oracle')
    p[ENTRY:ENTRY+len(test_code)]=test_code
    timing=[] if banked else [
        {'sample':i,'group':i,'kind':name,'enter':ENTRY+labels[f'group_{i}_enter'],
         'leave':ENTRY+labels[f'group_{i}_leave'],'first_record':groups[i-1][0]}
        for i,name in enumerate(('first_valid','first_invalid','command_transition'),1)]
    fingerprint=write_cartridge(output,p)
    (output/'vm.s').write_text(source)
    (output/'runner.s').write_text(runner_source)
    baseline=4*len(a.states)+4*len(a.commands)+4*sum(len(s.cues) for s in a.states)
    return {'mode':mode,'negative':negative,'fixture_sha256':fingerprint,
            'program_sha256':sha(p),'vm_sha256':sha(code),'data_bytes':packed.size,
            'timeline_bytes':len(packed.stream),'dictionary_bytes':len(packed.dictionary),
            'directory_bytes':len(packed.directory),'command_bytes':len(packed.commands),
            'vm_bytes':len(code),'total_bytes':packed.size+len(code),
            'unshared_inline_data_bytes':baseline,'states':len(a.states),
            'cues_in_unshared_timelines':sum(len(s.cues) for s in a.states),
            'command_rules':len(a.commands),'case_counts':[n for _,n,_,_ in groups],
            'replicas':len(COMBAT_WINDOWS) if banked else 1,
            'total_replicated_bytes':(packed.size+len(code))*(len(COMBAT_WINDOWS) if banked else 1),
            'timing_points':timing}


def qualify(m,r):
    n=m['case_counts'];negative=m['negative']
    counts=[0]*16 if negative else n+[0]*(16-len(n))
    require(r['magic']==(FAIL if negative else PASS) and r['failure']==(3 if negative else 0)
            and r['group']==(1 if negative else len(n)) and r['completed']==sum(counts)
            and r['group_counts']==counts,'unexpected animation CPU result')


def capacity_screen(m):
    # Compare against previous synthetic package's actual block sizes, not
    # just totals. Candidate runs are NOT owned or verified free.
    evidence=Path(__file__).resolve().parents[2]/'docs/evidence/roster-id20-extension-package-2026-12-19.json'
    old=json.loads(evidence.read_text())['preflight']['payload_manifest']
    require(all(isinstance(b,list) and len(b)==7 and type(b[5]) is int
                and b[4]-b[3]==b[5] for b in old),'unexpected historical manifest format')
    fixed=[b[5] for b in old if b[0]=='fixed']
    bank=[b[5] for b in old if b[0]=='bank0']
    runs=[pair(r) for r in load_evidence('collision-dispatch')['common_page_screen']['page_sized_run_intervals']]
    runs=subtract_intervals(runs,[*PROTECTED_RANGES,*((a,b) for a,b,_ in BANK_EXCLUSIONS)])
    caps=[b-a for a,b in runs]
    new=[m[k] for k in ('directory_bytes','command_bytes','timeline_bytes','dictionary_bytes','vm_bytes') if m[k]]
    capacity={'fixed_candidate_bytes':sum(fixed_screen_capacities()),
              'fixed_previous_plus_vm_bytes':sum(fixed)+sum(new),
              'fixed_combined_geometric_fit':can_pack(fixed+new,fixed_screen_capacities()),
              'bank_candidate_bytes_per_window':sum(caps),'bank_previous_plus_vm_bytes_per_window':sum(bank)+sum(new),
              'bank_combined_geometric_fit':can_pack(bank+new,caps),'confirmed_owned_bytes':0}
    return capacity

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mame',required=True)
    parser.add_argument('--binutils-prefix',default='m68k-linux-gnu-')
    parser.add_argument('--bios-dir',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=False)
    results=[]
    for profile in ('aes:unibios40','neogeo:euro'):
        for mode,negative in (('indexed',False),('inline',False),('indexed',True),('banked',False)):
            out=args.out/(profile.replace(':','-')+'-'+mode+('-negative' if negative else ''))
            manifest=build(out,args.binutils_prefix,mode,negative)
            r=run_mame(args.mame,profile,out.resolve(),args.bios_dir.resolve(),120,
                       None if negative else manifest['timing_points'])
            qualify(manifest,r)
            results.append({'profile':profile,'manifest':manifest,'cpu_result':r})
            print(profile,mode,negative,r['completed'],manifest['total_bytes'],'PASS',flush=True)
    capacity=capacity_screen(results[0]['manifest'])
    report={'capacity_screen':capacity,'status':'PASS_ORIGINAL_ANIMATION_VM_ONLY','emulator':subprocess.check_output([args.mame,'-version'],text=True).strip(),
            'actual_game_tested':False,'activation_allowed':False,'production_rom_written':False,'profiles':results}
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()

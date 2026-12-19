#!/usr/bin/env python3
"""Compare original linear and bounded command dispatch on emulated MC68000.

Original diagnostic fixtures only; no native game assets or gameplay.
"""
from __future__ import annotations
import argparse
import concurrent.futures
from functools import lru_cache
import json
from pathlib import Path
import random
import struct
import subprocess

from roster_animation_bench import (fixture,TABLE,ORIGINS,HELPER,RECORD,record,runner,cases,capacity_screen)
from roster_emulator_bench import ENTRY,PASS,FAIL,_program,assemble,write_cartridge,run_mame,require
from roster_animation_codec import Animation,State,Cue,Command,encode,encode_searchable,encode_optimized,encode_tuned,tick,assembly,HOT_COMMANDS
from roster_capacity_gate import COMBAT_WINDOWS,MIB
from roster_extension_package import sha


def workload(name):
    if name=='normal':return fixture()
    if name in ('empty','single'):
        return Animation((State((Cue(255,255,255),Cue(1,0,0)),0),),
                         () if name=='empty' else (Command(0,255,0),),256,256,0)
    if name in ('hot7','hot8','hot9'):
        n=int(name[3:])
        return Animation((State((Cue(3,0,0),),0),),
                         tuple(Command(0,i,0) for i in range(n,0,-1)),1,1,0)
    if name=='wide':
        cues=tuple(Cue(1,i,0) for i in range(3))
        return Animation(tuple(State((c,)*n,(i+1)%3) for i,(c,n) in enumerate(zip(cues,(255,1,1)))),
                         (Command(0,1,1),),3,1,0)
    require(name=='maximum','unknown workload')
    # All fields' upper legal boundaries: 256 states, 255 rules, 255 frames,
    # 255 ticks per cue, highest pose/body IDs, highest local attack ID.
    cues=(Cue(1,0,0,0),Cue(2,1,1,127),Cue(3,2,2),Cue(255,255,255))
    states=tuple(State((cues[i%4],),(i+1)%256) for i in range(255))
    states+=(State(tuple(cues[i%4] for i in range(254))+(cues[-1],),0),)
    commands=tuple(Command(0,i,(i*37)%256) for i in range(1,241))
    commands+=tuple(Command(i,255,(i+1)%256) for i in range(241,256))
    return Animation(states,commands,256,256,128)


@lru_cache(maxsize=8)
def command_entries(packed):
    return tuple(((c.state<<8)|c.event,c.target) for c in packed.command_records())

def command_model(packed,key):
    """Independent host model of the unsigned binary interval; count comparisons."""
    entries=command_entries(packed)
    if not entries or not key&255:return None,0
    comparisons=0
    hot=min(HOT_COMMANDS,len(entries))
    for k,target in entries[:hot]:
        comparisons+=1
        if key==k:return target,comparisons
    lo,hi=hot,len(entries)
    while lo<hi:
        mid=(lo+hi)//2
        k,target=entries[mid];comparisons+=1
        if key==k:return target,comparisons
        if key<k:hi=mid
        else:lo=mid+1
    return None,comparisons


def key_coverage(a, *, tuned=False):
    p=(encode_tuned if tuned else encode_searchable)(a,indexed=True)
    expected={(c.state<<8)|c.event:c.target for c in a.commands}
    worst=0
    for key in range(65536):
        result,count=command_model(p,key)
        require(result==expected.get(key),'dispatch model mismatch')
        worst=max(worst,count)
    require(worst<=HOT_COMMANDS+8,'hybrid comparison bound violated')
    return {'keys':65536,'max_key_comparisons':worst}


def timed(a):
    ordered=sorted(a.commands,key=lambda c:(c.state,c.event))
    samples=[('idle_no_event',(0,0,0),0)]
    if ordered:
        for name,c in (('first_key',ordered[0]),('middle_key',ordered[len(ordered)//2]),('last_key',ordered[-1])):
            samples.append((name,(c.state,0,0),c.event))
    present={(c.state,c.event) for c in a.commands}
    # Highest absent unsigned key in the actual state range, and first
    # missing nonzero event in state zero (or a state's absent event).
    absent=[(s,e) for s in range(len(a.states)) for e in range(1,256) if (s,e) not in present]
    first,last=absent[0],absent[-1]
    samples += [('missing_low',(first[0],0,0),first[1]),('missing_high',(last[0],0,0),last[1]),
                ('invalid_state',(65535,0,0),0),('invalid_frame',(0,65535,0),0),
                ('invalid_elapsed',(0,0,65535),1),('invalid_event',(0,0,0),65535)]
    s=len(a.states)-1; f=len(a.states[s].cues)-1
    samples.append(('last_frame_tick',(s,f,a.states[s].cues[f].duration-1),0))
    return [(name,[record(a,c,e)]) for name,c,e in samples]


def bulk(a,name):
    out=[]
    def add(s,f,t,e):out.append(record(a,(s,f,t),e))
    if name=='normal':
        for group in cases(a)[:2]:out.extend(group)
    # Exhaustive 256 event values at each representative state; all states
    # for the normal workload, selected boundary states plus every matching
    # key for the maximum workload.
    selected=range(len(a.states)) if name!='maximum' else (0,1,127,128,240,241,254,255)
    for s in selected:
        for e in range(256):add(s,0,0,e)
    for s,state in enumerate(a.states):
        for f,c in enumerate(state.cues):
            for t in {0,c.duration-1}:
                for e in (0,1,127,128,255):add(s,f,t,e)
    for c in a.commands:
        add(c.state,0,0,c.event)
    for s in (0,len(a.states)-1):
        for bad in (256,32768,65535):
            add(s,bad,0,0);add(s,0,bad,1);add(s,0,0,bad)
    for s in (len(a.states),65535):add(s,0,0,0)
    rng=random.Random(0x20)
    for _ in range(512):
        s=rng.randrange(len(a.states));f=rng.randrange(len(a.states[s].cues))
        add(s,f,rng.randrange(a.states[s].cues[f].duration),rng.randrange(256))
    # Stable deduplication (no inflated counts from duplicate cases).
    return list(dict.fromkeys(out))


def chain(a):
    rng=random.Random(0x68000);cursor=(0,0,0);out=[]
    for i in range(1024):
        event=0 if i%3 else rng.randrange(256)
        out.append(record(a,cursor,event));cursor=tick(a,*cursor,event)[:3]
    return out


def build(out,prefix,name,search,*,banked=False,negative=False,storage=None):
    a=workload(name);a.validate()
    packed=encode(a,indexed=True) if search=='linear' else encode_searchable(a,indexed=True)
    origins=tuple(x+0x200000 for x in ORIGINS) if banked else ORIGINS
    helper=HELPER+0x200000 if banked else HELPER
    src=assembly(packed,*origins,search=search);code,_=assemble(src,prefix)
    if storage in ('auto','tuned'):
        require(search=='binary','storage comparison requires hybrid search')
        candidates=[(packed,src,code)]
        for indexed in (True,False):
            q=encode_optimized(a,indexed=indexed)
            qs=assembly(q,*origins,search=search);qc,_=assemble(qs,prefix)
            candidates.append((q,qs,qc))
        if storage=='tuned':
            for indexed in (True,False):
                q=encode_tuned(a,indexed=indexed)
                qs=assembly(q,*origins,search=search);qc,_=assemble(qs,prefix)
                candidates.append((q,qs,qc))
        packed,src,code=min(candidates,key=lambda x:x[0].size+len(x[2]))
    p=bytearray(_program());p[0x180:0x190]=b'ROSTER-DIAG-2026'
    payloads=(packed.directory,packed.commands,packed.stream,packed.dictionary,code)
    for selector in COMBAT_WINDOWS if banked else (None,):
        offset=(selector+1)*MIB-0x200000 if banked else 0
        for i,(origin,data) in enumerate(zip((*origins,helper),payloads)):
            end=(*origins,helper,0x300000 if banked else 0x100000)[i+1]
            require(origin+len(data)<=end,'VM blocks overlap')
            p[offset+origin:offset+origin+len(data)]=data
    # Alter actual first sorted command's target for a known-invalid runtime
    # result, without altering the reference table.
    if negative:
        require(name=='normal' and search=='binary' and not banked,'invalid negative control')
        p[origins[1]+2]=0
    cursor=TABLE;groups=[];labels=[]
    def append(records):
        nonlocal cursor
        blob=b''.join(records);start=cursor;cursor+=len(blob)
        require(cursor<=ORIGINS[0] and 0<len(records)<=65536,'oracle capacity exceeded')
        p[start:cursor]=blob
        return start,len(records)
    data=bulk(a,name)
    sequence=chain(a)
    if banked:
        b=append(data);c=append(sequence)
        for selector in COMBAT_WINDOWS:
            groups.extend([(*b,False,selector),(*c,True,selector)])
    else:
        if name in ('normal','maximum') or storage is not None:
            for label,records in timed(a):
                groups.append((*append(records),False,None));labels.append(label)
        groups.extend([(*append(data),False,None),(*append(sequence),True,None)])
    require(len(groups)<=16,'mailbox overflow')
    runner_src=runner(groups,helper,strict=True);test_code,symbols=assemble(runner_src,prefix)
    require(ENTRY+len(test_code)<TABLE,'runner overlaps oracle')
    p[ENTRY:ENTRY+len(test_code)]=test_code
    timing=[{'sample':i,'group':i,'kind':label,'enter':ENTRY+symbols[f'group_{i}_enter'],
             'leave':ENTRY+symbols[f'group_{i}_leave'],'first_record':groups[i-1][0]}
            for i,label in enumerate(labels,1)]
    fingerprint=write_cartridge(out,p)
    (out/'vm.s').write_text(src);(out/'runner.s').write_text(runner_src)
    return {'workload':name,'search':search,'banked':banked,'negative':negative,'fixture_sha256':fingerprint,
            'program_sha256':sha(p),'vm_sha256':sha(code),'data_bytes':packed.size,'vm_bytes':len(code),
            'total_bytes':packed.size+len(code),'directory_bytes':len(packed.directory),
            'command_bytes':len(packed.commands),'timeline_bytes':len(packed.stream),'dictionary_bytes':len(packed.dictionary),
            'directory_format':packed.directory_format,'command_format':packed.command_format,'tuned':packed.tuned,
            'indexed':packed.indexed,'storage':storage,
            'replicas':len(COMBAT_WINDOWS) if banked else 1,'states':len(a.states),'rules':len(a.commands),
            'bulk_cases':len(data),'chain_cases':len(sequence),'case_counts':[n for _,n,_,_ in groups],
            'timing_points':timing}


def qualify(m,r):
    n=m['case_counts'];negative=m['negative']
    counts=[1]+[0]*15 if negative else n+[0]*(16-len(n))
    require(r['magic']==(FAIL if negative else PASS) and r['failure']==(2 if negative else 0)
            and r['group']==(2 if negative else len(n)) and r['completed']==sum(counts)
            and r['group_counts']==counts,'unexpected strict CPU verdict')


def comparison(results):
    rows=[]
    for profile in ('aes:unibios40','neogeo:euro'):
        for name in ('normal','maximum'):
            entries=[r for r in results if r['profile']==profile and r['manifest']['workload']==name
                     and not r['manifest']['negative'] and not r['manifest']['banked']]
            by={r['manifest']['search']:r for r in entries};require(set(by)=={'linear','binary'},'comparison incomplete')
            l,b=by['linear'],by['binary']
            require(l['manifest']['data_bytes']==b['manifest']['data_bytes'],'unexpected command table growth')
            delta=b['manifest']['total_bytes']-l['manifest']['total_bytes']
            require(delta<=64,'binary helper size budget exceeded')
            def samples(x):return {t['kind']:t['first_case_cycles'] for t in x['cpu_result']['cycle_samples']}
            lt,bt=samples(l),samples(b);require(lt.keys()==bt.keys(),'timing labels disagree')
            require(bt['idle_no_event']<=lt['idle_no_event'],'no-event regression')
            require(bt['missing_high']<lt['missing_high'],'late miss not improved')
            require(all(bt[k]<=lt[k] for k in lt),'sampled path latency regression')
            if name=='maximum':require(bt['last_key']<lt['last_key'],'late match not improved')
            rows.append({'profile':profile,'workload':name,'extra_bytes':delta,
                         'cycles':{k:{'linear':lt[k],'binary':bt[k],'delta':bt[k]-lt[k]} for k in lt}})
    return rows


def compare_storage(results, *, before="legacy", after="auto", names=("normal","maximum","empty","single","wide")):
    comparisons=[]
    for p in ('aes:unibios40','neogeo:euro'):
        for name in names:
            by={x['manifest']['storage']:x for x in results
                if x['profile']==p and x['manifest']['workload']==name}
            require(set(by)=={before,after},'storage comparison incomplete')
            a,b=by[before],by[after]
            old,new=a['manifest'],b['manifest']
            require(old['case_counts']==new['case_counts'],'storage changed cases')
            require(new['total_bytes']<=old['total_bytes'],'storage increased')
            def cycles(x):
                return {t['kind']:t['first_case_cycles'] for t in x['cpu_result']['cycle_samples']}
            ac,bc=cycles(a),cycles(b)
            require(ac.keys()==bc.keys() and ac,'missing storage timing samples')
            require(all(bc[k]<=ac[k] for k in ac),f'{p} {name} storage latency regression: {ac} -> {bc}')
            comparisons.append({'profile':p,'workload':name,'legacy_bytes':old['total_bytes'],
                'optimized_bytes':new['total_bytes'],'saved_bytes':old['total_bytes']-new['total_bytes'],
                'directory_format':new['directory_format'],'command_format':new.get('command_format','wide'),
                'indexed':new['indexed'],
                'cycles':{k:{'legacy':ac[k],'optimized':bc[k],'delta':bc[k]-ac[k]} for k in ac}})
    return comparisons


def storage_bench(args):
    tuned=getattr(args,'tuned_comparison',False)
    names=('normal','maximum','empty','single','wide','hot7','hot8','hot9') if tuned else ('normal','maximum','empty','single','wide')
    before,after=('auto','tuned') if tuned else ('legacy','auto')
    def job(task):
        profile,name,storage=task
        out=args.out/(profile.replace(':','-')+'-'+name+'-'+storage)
        m=build(out,args.binutils_prefix,name,'binary',storage=storage)
        retries=0
        try:
            r=run_mame(args.mame,profile,out.resolve(),args.bios_dir.resolve(),120,m['timing_points'])
        except ValueError as exc:
            # One retry is permitted only for this known initialization error,
            # before any emulator verdict. Preserve the failed boot log.
            if "Attempted to map non-existent port 'IN5'" not in str(exc):
                raise
            (out/'mame.log').rename(out/'mame-boot-failure.log')
            retries=1
            r=run_mame(args.mame,profile,out.resolve(),args.bios_dir.resolve(),120,m['timing_points'])
        qualify(m,r)
        print(profile,name,storage,m['total_bytes'],r['completed'],'PASS',flush=True)
        return {'profile':profile,'manifest':m,'cpu_result':r,'boot_retries':retries}
    tasks=[(p,n,s) for p in ('aes:unibios40','neogeo:euro')
                  for n in names for s in (before,after)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results=list(pool.map(job,tasks))
    (args.out/'raw.json').write_text(json.dumps(results,indent=2)+'\n')
    comparisons=compare_storage(results,before=before,after=after,names=names)
    report={'status':'PASS_ORIGINAL_TUNED_COMPARISON_ONLY' if tuned else 'PASS_ORIGINAL_STORAGE_COMPARISON_ONLY',
        'actual_game_tested':False,'activation_allowed':False,'production_rom_written':False,
        'emulator':subprocess.check_output([args.mame,'-version'],text=True).strip(),
        'baseline_storage':before,'candidate_storage':after,
        'host_key_coverage':{name:key_coverage(workload(name),tuned=tuned) for name in names},
        'comparisons':comparisons,'profiles':results}
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mame',required=True);parser.add_argument('--binutils-prefix',default='m68k-linux-gnu-')
    parser.add_argument('--bios-dir',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--storage-comparison',action='store_true')
    parser.add_argument('--tuned-comparison',action='store_true')
    parser.add_argument('--jobs',type=int,default=2)
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=False)
    if args.storage_comparison or args.tuned_comparison:
        storage_bench(args)
        return
    coverage={name:key_coverage(workload(name)) for name in ('normal','maximum','empty','single')}
    results=[]
    for profile in ('aes:unibios40','neogeo:euro'):
        for name,search,banked,negative in (
            ('normal','linear',False,False),('normal','binary',False,False),
            ('maximum','linear',False,False),('maximum','binary',False,False),
            ('empty','binary',False,False),('single','binary',False,False),
            ('normal','binary',True,False),('normal','binary',False,True)):
            tag='-banked' if banked else '-negative' if negative else ''
            out=args.out/(profile.replace(':','-')+'-'+name+'-'+search+tag)
            m=build(out,args.binutils_prefix,name,search,banked=banked,negative=negative)
            r=run_mame(args.mame,profile,out.resolve(),args.bios_dir.resolve(),120,
                       None if negative else m['timing_points'])
            qualify(m,r);results.append({'profile':profile,'manifest':m,'cpu_result':r})
            print(profile,name,search,tag,r['completed'],'PASS',flush=True)
    comp=comparison(results)
    normal=next(r['manifest'] for r in results if r['manifest']['workload']=='normal' and r['manifest']['search']=='binary')
    report={'status':'PASS_ORIGINAL_COMMAND_DISPATCH_ONLY','actual_game_tested':False,
            'activation_allowed':False,'production_rom_written':False,
            'emulator':subprocess.check_output([args.mame,'-version'],text=True).strip(),
            'host_key_coverage':coverage,'capacity_screen':capacity_screen(normal),
            'comparisons':comp,'profiles':results}
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':main()

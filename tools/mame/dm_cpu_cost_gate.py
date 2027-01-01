#!/usr/bin/env python3
"""Audit debugger-based CPU span timestamps; never a release cadence gate.
Breakpoints can perturb scheduling. Compare the same binary without debugger.
IRQ body spans exclude exception entry and RTE instruction. The reported
sprite/body overlap is measured, not a claim of exact exclusive CPU cycles.
"""
import argparse
from bisect import bisect_left
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

COLUMNS=('segment','frame','kind','cycle','pc','sp','sr','aux')
POINTS={
 'sprite_enter':{0xbb60},'sprite_return':{0xbc12,0xbc18},
 'object_enter':{0xbbc4},'object_return':{0xbbd0},'object_abort':{0xbc14},
 'update':{0xe7b4},'d410_enter':{0xe9a4},'d410_return':{0xe9aa},
 'bios_enter':{0xe9ac},'bios_return':{0xe9b2},'hud_enter':{0xe9c8},'hud_return':{0xe9ce},
 'hud2_enter':{0xe9d6},'hud2_return':{0xe9dc},'wait_enter':{0xeac8},'wait_return':{0xead2},
 'irq1_enter':{0x901a},'irq1_return':{0x92a0},'irq2_enter':{0x9020},
 'irq2_return':{0x10eac8,0x04da10,0x2f9dc8,0x2f9e96,0x2f9fdc},
 'irq3_enter':{0x92e6},'irq3_return':{0x92ee},
}

def merge(spans):
    out=[]
    for a,b in sorted(spans):
        if a>b: raise ValueError('negative span')
        if out and a<=out[-1][1]:out[-1]=(out[-1][0],max(out[-1][1],b))
        else:out.append((a,b))
    return out

def overlap(spans,a,b):
    i=max(0,bisect_left(spans,(a,))-1);total=0
    while i<len(spans) and spans[i][0]<b:
        x,y=spans[i];total+=max(0,min(b,y)-max(a,x));i+=1
    return total

def intersect(a,b):
    out=[];i=j=0
    while i<len(a) and j<len(b):
        x,y=a[i];u,v=b[j];lo=max(x,u);hi=min(y,v)
        if lo<hi:out.append((lo,hi))
        if y<=v:i+=1
        else:j+=1
    return out

def describe(xs):
    return dict(n=len(xs),median=median(xs),max=max(xs),sum=sum(xs)) if xs else dict(n=0)

def analyze(cadence_path,trace_path,phase_path):
    try:
        cad={}
        with cadence_path.open(newline='') as f:
            for r in csv.DictReader(f):
                k=(int(r['segment']),int(r['frame']))
                if k in cad:raise ValueError('duplicate cadence frame')
                cad[k]=r
        groups=defaultdict(list)
        with trace_path.open(newline='') as f:
            rd=csv.DictReader(f)
            if tuple(rd.fieldnames or ())!=COLUMNS:raise ValueError('invalid trace header')
            for row in rd:
                if None in row or any(x is None for x in row.values()):raise ValueError('ragged trace row')
                k=(int(row['segment']),int(row['frame']));t=int(row['cycle']);pc=int(row['pc'],16);sp=int(row['sp'],16);sr=int(row['sr'],16)
                groups[k].append((row['kind'],t,pc,sp,sr,row['aux']))
        if set(cad)!=set(groups) or not cad:raise ValueError('trace/cadence frames differ')
        spans=defaultdict(list); opened={}; counters=Counter(); points=Counter(); frames=[]; end=None; seg=None
        for k,r in cad.items():
            es=groups[k]
            if len(es)<2 or es[0][0]!='begin' or es[-1][0]!='end':raise ValueError('missing boundary')
            a,b=es[0][1],es[-1][1]
            if a>=b or abs(b-a-int(r['period_cycles']))>32:raise ValueError('CPU cycle boundary differs from video interval')
            if seg!=k[0]:
                if opened: counters['segment_open']+=len(opened);opened={}
                seg=k[0];end=None
            if end is not None and end!=a:raise ValueError('noncontiguous CPU cycle boundary')
            end=b
            if [x[1] for x in es]!=sorted(x[1] for x in es):raise ValueError('nonmonotonic event time')
            scan=int(es[0][5]); bus=list(map(int,es[-1][5].split(':')))
            if scan<0 or len(bus)!=4 or min(bus)<0:raise ValueError('invalid scan/bus accounting')
            local=Counter()
            for kind,t,pc,sp,sr,aux in es[1:-1]:
                if kind not in POINTS or pc not in POINTS[kind] or sp&1 or not 0x100000<=sp<0x110000:raise ValueError(f'bad point {kind} {pc:x} {sp:x}')
                points[kind]+=1;local[kind]+=1
                if kind=='update':continue
                category,action=kind.rsplit('_',1)
                if action=='enter':
                    if category in opened: raise ValueError(f'nested {category} span')
                    opened[category]=(t,sp)
                else:
                    old=opened.get(category)
                    if old is None:
                        # Conditional HUD branches reach their call return
                        # without a call, and a first sampled frame may start
                        # mid-function.
                        if category in ('hud','hud2') or len(frames)==0:counters[f'unpaired_{category}']+=1;continue
                        raise ValueError(f'unpaired {category} return')
                    expected=old[1]+(4 if category=='object' and action=='return' else 0)
                    if sp!=expected:
                        if category=='sprite' and sp<expected: # inner tail RTS on abort
                            counters['inner_sprite_return']+=1;continue
                        raise ValueError(f'{category} SP mismatch {sp:x} != {expected:x}')
                    del opened[category];spans[category].append((old[0],t))
            if local['update']!=int(r['updates']):raise ValueError('update markers disagree with cadence')
            # Native IRQ1 entries match observed native video acknowledgments.
            # A boundary can split entry from ack; compare aggregate below.
            frames.append(dict(frame=k[1],begin=a,end=b,updates=int(r['updates']),scan=scan,bus_address=bus[0],bus_data=bus[1],bus_modulo=bus[2],bus_reads=bus[3],irq1=local['irq1_enter'],irq2=local['irq2_enter']))
        counters['end_open']=len(opened)
        with phase_path.open(newline='') as f:
            phase=list(csv.DictReader(f))
        qualified=sum(e['event']=='raster_ack' and int(e['pc'],16)==0x10ea80 for e in phase)
        total=sum(e['event']=='raster_ack' for e in phase)
        if total!=sum(int(r['raster_irqs']) for r in cad.values()):raise ValueError('phase ACK totals disagree with cadence')
        if abs(points['irq1_enter']-sum(int(r['video_irqs']) for r in cad.values()))>1 or abs(points['irq2_enter']-qualified)>1:raise ValueError('IRQ entry totals disagree with qualified native ACKs')
        irq=merge([s for k,v in spans.items() if k.startswith('irq') for s in v]); sprite=merge(spans['sprite']);obj=merge(spans['object'])
        sprite_irq=intersect(sprite,irq);object_irq=intersect(obj,irq)
        for f in frames:
            a,b=f['begin'],f['end'];f['sprite_cycles']=overlap(sprite,a,b);f['sprite_irq_body_cycles']=overlap(sprite_irq,a,b);f['sprite_minus_irq_body_cycles']=f['sprite_cycles']-f['sprite_irq_body_cycles'];f['object_cycles']=overlap(obj,a,b);f['object_minus_irq_body_cycles']=f['object_cycles']-overlap(object_irq,a,b);f['irq_body_cycles']=overlap(irq,a,b)
            for name in ('wait','d410','bios','hud','hud2'):f[name+'_cycles']=overlap(spans[name],a,b)
        keys=('sprite_cycles','sprite_irq_body_cycles','sprite_minus_irq_body_cycles','object_cycles','object_minus_irq_body_cycles','irq_body_cycles','wait_cycles','d410_cycles','bios_cycles','hud_cycles','hud2_cycles','scan','bus_data','bus_address','bus_modulo','bus_reads')
        summary={name:{k:describe([f[k] for f in frames if (f['updates']==0)==miss]) for k in keys} for name,miss in [('missed',True),('updated',False)]}
        return dict(status='PASS',frames=len(frames),points=dict(points),edge_cases=dict(counters),span_counts={k:len(v) for k,v in spans.items()},summary=summary,per_frame=frames,qualification='diagnostic only: debugger can perturb scheduling; IRQ body excludes exception entry and RTE')
    except (OSError,ValueError,TypeError,KeyError,csv.Error) as ex:return dict(status='INCOMPLETE',reason=str(ex))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('cadence',type=Path);p.add_argument('trace',type=Path);p.add_argument('phase',type=Path);p.add_argument('--out',type=Path);a=p.parse_args();r=analyze(a.cadence,a.trace,a.phase);s=json.dumps(r,indent=2)+'\n'
    if a.out:a.out.write_text(s)
    print(r['status'],r.get('reason',r.get('span_counts')));return int(r['status']!='PASS')
if __name__=='__main__':raise SystemExit(main())

#!/usr/bin/env python3
"""Reconcile per-video-frame PC/VRAM-region counts with both existing
independent bus summaries. Compare per-frame medians, not CPU occupancy.
"""
import argparse,csv,json,re
from collections import Counter,defaultdict
from pathlib import Path
from statistics import median
KINDS=('address','data','modulo','reads')
REGIONS=('scb1','scb2','scb3','scb4','other')
def analyze(cadence,bus,pcs,trace):
    try:
        def read(p):
            with p.open(newline='') as f:return list(csv.DictReader(f))
        def key(r):return int(r['segment']),int(r['frame'])
        c=read(cadence); b=read(bus); p=read(pcs); t=read(trace)
        cr={key(r):r for r in c};br={key(r):r for r in b}
        if not cr or len(cr)!=len(c) or len(br)!=len(b) or cr.keys()!=br.keys():raise ValueError('frame alignment')
        by=defaultdict(Counter); aggregate=Counter();seen=set()
        for r in t:
            k=key(r);pc,kind,region,n=r['pc'],r['kind'],r['region'],int(r['count'])
            if k not in cr or not re.fullmatch('[0-9a-f]{6}',pc) or not 0xbb5e<=int(pc,16)<=0xce80 or kind not in KINDS or n<=0:
                raise ValueError('invalid per-frame PC record')
            if (kind=='data' and region not in REGIONS) or (kind!='data' and region!='-'):
                raise ValueError('invalid per-frame region')
            item=(pc,kind,region)
            if (k,item) in seen:raise ValueError('duplicate per-frame PC record')
            seen.add((k,item));by[k][item]+=n;aggregate[(pc,kind)]+=n
        ref=Counter()
        for r in p:
            k=(r['pc'],r['kind']);n=int(r['count'])
            if k in ref or n<=0:raise ValueError('invalid aggregate PC record')
            ref[k]=n
        if not t or aggregate!=ref:raise ValueError('aggregate PC disagreement')
        classes=defaultdict(list)
        for k,r in cr.items():
            f=Counter()
            for (_,kind,region),n in by[k].items():
                f[kind]+=n
                if kind=='data':f[region]+=n
            if any(f[x]!=int(br[k][x]) for x in (*KINDS,*REGIONS)):raise ValueError('per-frame bus disagreement')
            u=int(r['updates'])
            if u not in (0,1):raise ValueError('double or invalid update count')
            classes['missed' if u==0 else 'updated'].append(k)
        stats={}
        for group,keys in classes.items():
            sums=Counter()
            for k in keys:sums.update(by[k])
            stats[group]={'frames':len(keys),'top':{}}
            for cat in (*REGIONS,'address','modulo','reads'):
                items=sorted((x for x in sums if x[2]==cat or x[1]==cat),key=lambda x:-sums[x])[:12]
                stats[group]['top'][cat]=[
                    dict(pc=x[0],kind=x[1],region=x[2],sum=sums[x],median_per_frame=median(by[k][x] for k in keys),
                         max_per_frame=max(by[k][x] for k in keys)) for x in items]
        return dict(status='PASS',frames=len(cr),records=len(t),classes=stats,
                    note='Counts per video frame, not exclusive CPU cycles or causation')
    except (OSError,ValueError,TypeError,KeyError,csv.Error) as ex:return dict(status='INCOMPLETE',reason=str(ex))
def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ('cadence','bus','pcs','trace'):a.add_argument(n,type=Path)
    a.add_argument('--out',type=Path);x=a.parse_args()
    r=analyze(x.cadence,x.bus,x.pcs,x.trace);s=json.dumps(r,indent=2)+'\n'
    if x.out:x.out.write_text(s)
    print(r['status'],r.get('reason',r.get('frames')));return int(r['status']!='PASS')
if __name__=='__main__':raise SystemExit(main())

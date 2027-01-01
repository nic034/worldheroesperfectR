#!/usr/bin/env python3
"""Attribute frame-boundary misses to observed update-to-update intervals.
Not a release gate: preserves the existing zero-update-frame metric.
Bus spans are elapsed envelopes, not exact CPU use.
"""
import argparse
import csv
import json
from pathlib import Path
from statistics import median
from collections import Counter

def analyze(cadence,bus):
    try:
        def read(p):
            with p.open(newline='') as f:return list(csv.DictReader(f))
        c=read(cadence); b=read(bus)
        if not c or len(c)!=len(b):raise ValueError('incomplete frame coverage')
        segments=[]; rows=[]; previous=None; elapsed=0
        for cr,br in zip(c,b):
            k=int(cr['segment']),int(cr['frame'])
            if k!=(int(br['segment']),int(br['frame'])):raise ValueError('unaligned bus frame')
            if previous is None or k[0]!=previous[0]:
                if previous is not None and k[0]<=previous[0]:raise ValueError('unordered segment')
                if rows:segments.append(rows)
                rows=[];elapsed=0
            elif k[1]!=previous[1]+1:raise ValueError('missing or duplicate frame')
            previous=k
            period,updates,off=(int(cr[f]) for f in ('period_cycles','updates','update_offset_cycles'))
            lo,hi=int(br['first_cycle']),int(br['last_cycle'])
            accesses=sum(int(br[f]) for f in ('address','data','modulo','reads'))
            if period<=0 or updates not in (0,1) or (updates and not 0<=off<=period) or (not updates and off!=-1):
                raise ValueError('invalid single-update timestamp')
            if (accesses and not 0<=lo<=hi<=period) or (not accesses and (lo,hi)!=(-1,-1)):
                raise ValueError('invalid bus span')
            rows.append(dict(segment=k[0],frame=k[1],start=elapsed,end=elapsed+period,
                             period=period,update=elapsed+off if updates else None,
                             bus=(elapsed+lo,elapsed+hi) if accesses else None,
                             access_count=accesses,interrupted_pc=cr['interrupted_pc']))
            elapsed+=period
        if rows:segments.append(rows)
        results=[];misses=[];unbounded=[];groups=Counter()
        for rr in segments:
            ticks=[(i,r['update']) for i,r in enumerate(rr) if r['update'] is not None]
            used=set()
            for (i,t),(j,u) in zip(ticks,ticks[1:]):
                if u<=t:raise ValueError('non-monotonic update event')
                period=median(r['period'] for r in rr[i:j+1])
                n=u-t;bucket='long_ge_1_5_periods' if n*2>=3*period else 'shorter_than_1_5_periods'
                groups[bucket]+=1
                envelopes=[(max(t,r['bus'][0]),min(u,r['bus'][1])) for r in rr[i:j+1] if r['bus']]
                envelope=sum(max(0,y-x) for x,y in envelopes)
                rec=dict(segment=rr[i]['segment'],from_frame=rr[i]['frame'],to_frame=rr[j]['frame'],
                         cycles=n,period=period,bucket=bucket,bus_envelope_cycles=envelope,missed_video_frames=j-i-1)
                results.append(rec)
                for k in range(i+1,j):
                    r=rr[k];used.add(k)
                    misses.append(dict(segment=r['segment'],frame=r['frame'],interrupted_pc=r['interrupted_pc'],
                                       update_interval_cycles=n,period=period,bucket=bucket,
                                       frame_has_native_bus=r['bus'] is not None,
                                       interval_bus_envelope_cycles=envelope))
            for i,r in enumerate(rr):
                if r['update'] is None and i not in used:unbounded.append(dict(segment=r['segment'],frame=r['frame']))
        if not results:raise ValueError('no bounded update intervals')
        lengths=[r['cycles'] for r in results]
        cross=Counter((r['bucket'],'bus' if r['frame_has_native_bus'] else 'no_bus') for r in misses)
        return dict(status='PASS',frames=sum(map(len,segments)),intervals=len(results),
                    interval_median_cycles=median(lengths),interval_max_cycles=max(lengths),
                    interval_buckets=dict(groups),bounded_misses=len(misses),unbounded_misses=unbounded,
                    missed_cross_tab={a+'/'+b:v for (a,b),v in sorted(cross.items())},
                    misses=misses,intervals_detail=results,
                    note='1.5 periods is descriptive only, not a release threshold; bus envelopes are not CPU occupancy')
    except (OSError,ValueError,TypeError,KeyError,csv.Error) as ex:return dict(status='INCOMPLETE',reason=str(ex))

def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('cadence',type=Path);a.add_argument('bus',type=Path);a.add_argument('--out',type=Path);x=a.parse_args()
    r=analyze(x.cadence,x.bus);s=json.dumps(r,indent=2)+'\n'
    if x.out:x.out.write_text(s)
    print(r['status'],r.get('reason',r.get('missed_cross_tab')));return int(r['status']!='PASS')
if __name__=='__main__':raise SystemExit(main())

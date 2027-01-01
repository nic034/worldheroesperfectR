#!/usr/bin/env python3
"""Numerical diagnostic: ACK observations within the native sprite-bus envelope.

An envelope includes non-bus work and interrupts; it is not CPU occupancy.
An ACK is not evidence that an unobserved, scheduled IRQ was serviced or lost.
"""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from dm_deadline_diagnostic import analyze as deadline

def analyze(cadence, bus, phases):
    try:
        d=deadline(cadence,bus)
        if d['status']!='PASS':raise ValueError(d.get('reason','deadline audit'))
        def read(p):
            with p.open(newline='') as f:return list(csv.DictReader(f))
        def key(r):return int(r['segment']),int(r['frame'])
        c=read(cadence); b=read(bus); p=read(phases)
        by={key(r):[] for r in c}
        if len(by)!=len(c):raise ValueError('duplicate cadence frame')
        for r in p:
            k=key(r)
            if k not in by:continue # phase trace can include boundary frames
            if r['event']=='raster_ack' and int(r['pc'],16)==0x10ea80:
                by[k].append(r)
        groups=defaultdict(list); contexts=defaultdict(Counter)
        for cr,br in zip(c,b):
            k=key(cr);group='missed' if int(cr['updates'])==0 else 'updated'
            lo,hi=int(br['first_cycle']),int(br['last_cycle'])
            period=int(cr['period_cycles'])
            events=by[k]
            if any(not 0<=int(r['cycle'])<=period for r in events):
                raise ValueError('qualified ACK outside frame')
            ids=[int(r['irq_id']) for r in events]
            if len(set(ids))!=len(ids) or any(x<=0 for x in ids):
                raise ValueError('duplicate or invalid qualified IRQ ID')
            inside=[r for r in events if lo>=0 and lo<=int(r['cycle'])<=hi]
            row={f:int(br[f]) for f in ('address','data','scb1','scb2','scb3','scb4')}
            row.update(span=hi-lo if lo>=0 else 0, qualified_ack=len(events),
                       inside_ack=len(inside),bus_active=int(lo>=0))
            contexts[group].update(r['interrupted_pc'] for r in inside)
            groups[group].append(row)
        if not any(r['qualified_ack'] for rr in groups.values() for r in rr):
            raise ValueError('no qualified ACK observations')
        return dict(status='PASS',frames=len(c),groups={
            g:dict(frames=len(rr), medians={k:median(r[k] for r in rr) for k in rr[0]},
                   sums={k:sum(r[k] for r in rr) for k in ('qualified_ack','inside_ack','bus_active')},
                   top_inside_ack_pc=dict(contexts[g].most_common(10))) for g,rr in groups.items()},
            note='Descriptive overlap only; not CPU occupancy and not proof of missing IRQs')
    except (OSError,ValueError,TypeError,KeyError,csv.Error) as ex:
        return dict(status='INCOMPLETE',reason=str(ex))

def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ('cadence','bus','phases'):a.add_argument(n,type=Path)
    a.add_argument('--out',type=Path);x=a.parse_args()
    r=analyze(x.cadence,x.bus,x.phases);s=json.dumps(r,indent=2)+'\n'
    if x.out:x.out.write_text(s)
    print(r['status'],r.get('reason',''));return int(r['status']!='PASS')
if __name__=='__main__':raise SystemExit(main())

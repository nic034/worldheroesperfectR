#!/usr/bin/env python3
"""Read-only sprite bus accounting; elapsed bus span is not CPU occupancy."""
import argparse
import csv
import json
from pathlib import Path
import re
from collections import Counter
from statistics import median

KINDS=('address','data','modulo','reads')
REGIONS=('scb1','scb2','scb3','scb4','other')
COLUMNS=('segment','frame',*KINDS,*REGIONS,'first_cycle','last_cycle','minimum_data_gap')

def analyze(cadence,trace,pcs,log):
    try:
        cad={}
        with cadence.open(newline='') as f:
            for r in csv.DictReader(f):
                k=(int(r['segment']),int(r['frame']))
                if k in cad:raise ValueError('duplicate cadence frame')
                cad[k]=r
        scope_lines=re.findall(r'^SPRITE_BUS_SCOPE (.*)$',log.read_text(errors='replace'),re.M)
        if scope_lines not in ([],['v=2 ranges=bb5e-ce80']):raise ValueError('unknown bus scope')
        expanded=bool(scope_lines)
        totals=Counter();groups={'missed':[],'updated':[]};seen=set();gaps=[]
        with trace.open(newline='') as f:
            rd=csv.DictReader(f)
            if tuple(rd.fieldnames or ())!=COLUMNS:raise ValueError('invalid bus header')
            for r in rd:
                if None in r or any(v is None for v in r.values()):raise ValueError('ragged bus row')
                v={k:int(r[k]) for k in COLUMNS};key=(v['segment'],v['frame'])
                if key not in cad or key in seen:raise ValueError('unexpected/duplicate bus frame')
                seen.add(key)
                if min(v[k] for k in (*KINDS,*REGIONS))<0 or v['data']!=sum(v[k] for k in REGIONS):raise ValueError('bus region reconciliation failed')
                total=sum(v[k] for k in KINDS);first,last,gap=(v[k] for k in ('first_cycle','last_cycle','minimum_data_gap'))
                if total:
                    if not 0<=first<=last<=int(cad[key]['period_cycles']):raise ValueError('bus timing outside frame')
                elif (first,last)!=(-1,-1):raise ValueError('empty bus frame has time')
                if (v['data']<2 and gap!=-1) or (v['data']>=2 and not 0<=gap<=last-first):raise ValueError('invalid data-write separation')
                if gap>=0:gaps.append(gap)
                totals.update({k:v[k] for k in (*KINDS,*REGIONS)})
                v['elapsed_bus_span']=last-first if total else 0
                groups['missed' if int(cad[key]['updates'])==0 else 'updated'].append(v)
        if set(cad)!=seen or not seen or not totals['data']:raise ValueError('incomplete or empty bus coverage')
        counts=Counter();pc_seen=set();rowlist=[]
        with pcs.open(newline='') as f:
            rd=csv.DictReader(f)
            if tuple(rd.fieldnames or ())!=('pc','kind','count'):raise ValueError('bad PC header')
            for r in rd:
                if not re.fullmatch('[0-9a-f]{6}',r['pc']) or r['kind'] not in KINDS:raise ValueError('bad PC/kind')
                pc=int(r['pc'],16);n=int(r['count']);key=(pc,r['kind'])
                if key in pc_seen or n<=0 or not (0xbb5e<=pc<=0xce80 if expanded else (0xbb5e<=pc<=0xc57a or 0xcb1e<=pc<=0xce80)):raise ValueError('bad PC accounting')
                pc_seen.add(key);counts[r['kind']]+=n;rowlist.append(dict(pc=r['pc'],kind=r['kind'],count=n))
        if any(counts[k]!=totals[k] for k in KINDS):raise ValueError('PC totals disagree with frame totals')
        summary=re.findall(r'^SPRITE_BUS frames=(\d+) accesses=(\d+)$',log.read_text(errors='replace'),re.M)
        if len(summary)!=1 or tuple(map(int,summary[0]))!=(len(seen),sum(totals[k] for k in KINDS)):raise ValueError('bus summary mismatch')
        def describe(rr):
            keys=(*KINDS,*REGIONS,'elapsed_bus_span');return dict(frames=len(rr),median={k:median(r[k] for r in rr) for k in keys} if rr else {},max={k:max(r[k] for r in rr) for k in keys} if rr else {})
        return dict(status='PASS',scope='bb5e-ce80' if expanded else 'legacy-partial',frames=len(seen),totals=dict(totals),minimum_observed_data_gap=min(gaps,default=None),groups={k:describe(v) for k,v in groups.items()},top_data_pcs=sorted([r for r in rowlist if r['kind']=='data'],key=lambda x:-x['count'])[:20],note='Host-independent emulated elapsed cycles, not exclusive CPU occupancy or hardware bus timing')
    except (OSError,ValueError,TypeError,KeyError,csv.Error) as ex:return dict(status='INCOMPLETE',reason=str(ex))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('cadence',type=Path);p.add_argument('trace',type=Path);p.add_argument('pcs',type=Path);p.add_argument('log',type=Path);p.add_argument('--out',type=Path);a=p.parse_args();r=analyze(a.cadence,a.trace,a.pcs,a.log);s=json.dumps(r,indent=2)+'\n'
    if a.out:a.out.write_text(s)
    print(r['status'],r.get('reason',r.get('totals')));return int(r['status']!='PASS')
if __name__=='__main__':raise SystemExit(main())

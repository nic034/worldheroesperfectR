#!/usr/bin/env python3
"""Audit setup writes per native PC, versus independently counted bus accesses.

Same register values are observations, not proof that a bus write can be
removed: address writes can refresh the read buffer and change IRQ timing.
"""
import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

KINDS=('address','modulo')
HEADER=('segment','frame','pc','kind','count','same','partial')

def analyze(cadence,bus,pcs,setup,log):
    try:
        scopes=re.findall(r'^SPRITE_BUS_SCOPE (.*)$',log.read_text(),re.M)
        if scopes!=['v=2 ranges=bb5e-ce80']: raise ValueError('expanded trace scope absent')
        def read(p):
            with p.open(newline='') as f: return list(csv.DictReader(f))
        def key(r):return int(r['segment']),int(r['frame'])
        cr=read(cadence);c={key(r):int(r['updates']) for r in cr}
        if len(cr)!=len(c):raise ValueError('duplicate cadence frame')
        bb=read(bus); b={key(r):r for r in bb}
        if len(bb)!=len(b) or set(b)!=set(c) or not c:raise ValueError('missing or duplicate bus frame')
        expected=Counter();tail_expected=0
        for r in read(pcs):
            if r['pc']=='00bc04' and r['kind']=='data':tail_expected+=int(r['count'])
            if r['kind'] not in KINDS:continue
            k=r['pc'],r['kind']
            if k in expected:raise ValueError('duplicate PC')
            expected[k]=int(r['count'])
        by_pc=defaultdict(Counter)
        by_frame=defaultdict(Counter)
        by_group=defaultdict(Counter)
        seen=set()
        with setup.open(newline='') as f:
            rd=csv.DictReader(f)
            if tuple(rd.fieldnames or ())!=HEADER:raise ValueError('bad setup header')
            for r in rd:
                if None in r or any(v is None for v in r.values()):raise ValueError('ragged setup row')
                fk=key(r);p,k=r['pc'],r['kind'];sk=fk,p,k
                if fk not in c or sk in seen or k not in KINDS or not re.fullmatch('[0-9a-f]{6}',p) or not 0xbb5e<=int(p,16)<=0xce80:
                    raise ValueError('invalid setup key')
                seen.add(sk)
                n,s,m=(int(r[x]) for x in ('count','same','partial'))
                if n<=0 or min(s,m)<0 or s+m>n:raise ValueError('invalid setup counter')
                by_pc[p,k].update(count=n,same=s,partial=m)
                by_frame[fk].update({k:n,k+'_same':s,k+'_partial':m})
                group='missed' if c[fk]==0 else 'updated'
                by_group[group,p,k].update(count=n,same=s,partial=m)
        if {k:v['count'] for k,v in by_pc.items()}!=dict(expected):raise ValueError('setup PC reconciliation failed')
        for fk,row in b.items():
            for kind in KINDS:
                if by_frame[fk][kind]!=int(row[kind]):raise ValueError('setup frame reconciliation failed')
        marks=re.findall(r'^SPRITE_TAIL checks=(\d+) bad=(\d+)$',log.read_text(),re.M)
        # R13 first expanded recordings predate the optional tail guard.
        tail={'status':'NO_COVERAGE'}
        if marks:
            if len(marks)!=1:raise ValueError('duplicate tail summary')
            checks,bad=map(int,marks[0])
            if checks!=tail_expected or bad>checks:raise ValueError('tail accounting mismatch')
            tail=dict(status='FAIL' if bad else 'PASS' if checks else 'NO_COVERAGE',checks=checks,bad=bad)
            if bad:raise ValueError('tail VRAM restore mismatch')
        def desc(group):
            keys=[k for k,u in c.items() if (u==0)==(group=='missed')]
            fields=[k+s for k in KINDS for s in ('','_same','_partial')]
            return dict(frames=len(keys),median={f:median(by_frame[k][f] for k in keys) for f in fields} if keys else {})
        rows=[]
        for (p,k),v in sorted(by_pc.items()):
            rows.append(dict(pc=p,kind=k,**v,missed=dict(by_group['missed',p,k]),updated=dict(by_group['updated',p,k])))
        return dict(status='PASS',tail=tail,frames=len(c),groups={g:desc(g) for g in ('missed','updated')},pcs=rows,
                    note='Same-value setup writes are not necessarily removable; no hardware timing claim')
    except (OSError,ValueError,TypeError,KeyError,csv.Error) as ex:return dict(status='INCOMPLETE',reason=str(ex))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('cadence','bus','pcs','setup','log'):p.add_argument(n,type=Path)
    p.add_argument('--out',type=Path);a=p.parse_args()
    r=analyze(a.cadence,a.bus,a.pcs,a.setup,a.log);s=json.dumps(r,indent=2)+'\n'
    if a.out:a.out.write_text(s)
    print(r['status'],r.get('reason',r.get('groups')));return int(r['status']!='PASS')
if __name__=='__main__':raise SystemExit(main())

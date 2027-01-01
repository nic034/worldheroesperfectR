#!/usr/bin/env python3
"""Read-only native wait beam audit. Correlate credits to actual frame
boundaries and beam position, rather than assuming a counter increment is
an unconsumed update slot. Historical traces lacking beam data aren't
qualified by this additional audit.
"""
import argparse,csv,json
from collections import Counter
from pathlib import Path
from dm_wait_counter_gate import analyze as wait

def analyze(cadence,trace,native,beam,*,require_boundary=False):
    try:
        w=wait(cadence,trace,native_poll=True)
        if w['status']!='PASS':raise ValueError(w.get('reason','wait audit'))
        def read(p):
            with p.open(newline='') as f:return list(csv.DictReader(f))
        def key(r):return int(r['segment']),int(r['frame']),int(r['cycle'])
        pairs={(p['segment'],p['wait_frame'],p['wait_cycle']):p for p in w['pairs']}
        nr=read(native);br=read(beam)
        if not nr or len(nr)!=len(br) or len(nr)!=len(pairs):raise ValueError('incomplete beam coverage')
        counts=Counter();credits=[];seen=set()
        for n,b in zip(nr,br):
            k=key(n)
            if k!=key(b) or k not in pairs or k in seen:raise ValueError('unaligned/duplicate beam sample')
            seen.add(k);p=pairs[k]
            if int(b['entry_frame'])!=p['update_frame']:raise ValueError('beam entry frame disagrees with native update')
            start,end=int(b['entry_beam'],16),int(b['poll_beam'],16)
            if not (0<=start<=0xffff and 0<=end<=0xffff):raise ValueError('beam status outside word')
            fallback=int(n['fallback']);read=int(n.get('eligible_read',-1))
            natural=(fallback>=0 and read>=0 and read==int(n['snapshot'],16) and p['vblank_increments']==1 and (int(n['actual'],16)-read)&0xffff==1)
            if fallback>=0:
                counts['fallback']+=1
                if not natural:continue
            elif fallback!=-1 or p['vblank_increments']!=1:raise ValueError('unqualified credit')
            crossing=p['update_frame']!=p['wait_frame']
            before_blank=0x7c00<=start<0xf800
            in_blank=end>=0xf800
            r=dict(segment=k[0],update_frame=p['update_frame'],wait_frame=p['wait_frame'],
                   wait_cycle=k[2],entry_beam=f'{start:04x}',poll_beam=f'{end:04x}',
                   crossed_frame=crossing,entry_active_beam=before_blank,poll_blank=in_blank,mode='natural' if natural else 'credit')
            credits.append(r)
            counts['natural_crossing' if natural else 'credit']+=1
            if not crossing:counts['same_frame_credit']+=1
            if not before_blank:counts['entry_outside_active_beam']+=1
            if not in_blank:counts['poll_outside_blank']+=1
        fail=bool(require_boundary and any(counts[x] for x in ('same_frame_credit','entry_outside_active_beam','poll_outside_blank')))
        return dict(status='FAIL' if fail else 'PASS',require_boundary=require_boundary,counts=dict(counts),paired=len(pairs),credits=credits,
                    note='MAME frame-boundary and hardware beam observations; not real-board timing proof')
    except (OSError,ValueError,TypeError,KeyError,csv.Error) as ex:return dict(status='INCOMPLETE',reason=str(ex))
def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ('cadence','trace','native','beam'):a.add_argument(n,type=Path)
    a.add_argument('--require-boundary',action='store_true');a.add_argument('--out',type=Path);x=a.parse_args()
    r=analyze(x.cadence,x.trace,x.native,x.beam,require_boundary=x.require_boundary);s=json.dumps(r,indent=2)+'\n'
    if x.out:x.out.write_text(s)
    print(r['status'],r.get('reason',r.get('counts')));return int(r['status']!='PASS')
if __name__=='__main__':raise SystemExit(main())

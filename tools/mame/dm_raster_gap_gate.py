#!/usr/bin/env python3
"""Reconcile per-group raster observations with the independent summary.

A late ACK/scanline discontinuity is an observation, not proof of a missed
timer interrupt. This diagnostic never replaces the existing release gate.
"""
import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

FIELDS=('frame','line','step','pc','sr','reason','next_frame','next_line','written')
def analyze(log, trace, cadence):
    try:
        log=log.read_text()
        def metric(prefix,field):
            lines=[s for s in log.splitlines() if s.startswith(prefix+' ')]
            if len(lines)!=1:raise ValueError('missing or ambiguous '+prefix)
            entries=re.findall(r'\b(\w+)=(\d+)\b',lines[0])
            hits=[int(v) for k,v in entries if k==field]
            if len(hits)!=1:raise ValueError('missing or ambiguous '+field)
            return hits[0]
        with cadence.open(newline='') as f:
            cad={}
            for r in csv.DictReader(f):
                frame=int(r['frame']); u=int(r['updates'])
                if frame in cad or u<0:raise ValueError('ambiguous cadence frames')
                cad[frame]='missed' if u==0 else 'updated' if u==1 else 'double'
        if not cad:raise ValueError('empty cadence')
        counts=Counter();groups=defaultdict(Counter);pcs=defaultdict(Counter)
        previous=-1; terminal=False; measured=set()
        with trace.open(newline='') as f:
            rd=csv.DictReader(f,delimiter='\t')
            if tuple(rd.fieldnames or ())!=FIELDS:raise ValueError('bad group header')
            for r in rd:
                if None in r or any(v is None for v in r.values()):raise ValueError('ragged group row')
                fr,ln,st,nf,nl,wr=map(lambda k:int(r[k]),('frame','line','step','next_frame','next_line','written'))
                if terminal or fr<previous or not 24<=ln<239 or st not in (1,2,3,4) or wr not in (0,1):
                    raise ValueError('bad group order or values')
                if not re.fullmatch('[0-9a-f]{6}',r['pc']) or not re.fullmatch('[0-9a-f]{4}',r['sr']):
                    raise ValueError('bad group PC/SR')
                previous=fr
                if (nf,nl)==(-1,-1):reason='stop';terminal=True
                elif nf<fr or not -256<=nl<=511:raise ValueError('bad next ACK coordinate')
                elif nf!=fr:reason='frame_boundary'
                elif nl==ln+st:reason='paired'
                elif nl>ln+st:reason='late'
                else:reason='early_or_same'
                if reason!=r['reason']:raise ValueError('group classification disagrees with coordinates')
                g=cad.get(fr,'boundary')
                counts[reason]+=1;groups[g][reason]+=1
                if reason=='paired':
                    measured.add(fr);counts['samples']+=st;groups[g]['samples']+=st
                    if not wr:
                        counts['skipped']+=1;groups[g]['skipped']+=1;pcs['skipped'][r['pc']]+=1
                else:
                    counts['unmeasured']+=1;groups[g]['unmeasured']+=1;pcs[reason][r['pc']]+=1
        if not counts['paired']:raise ValueError('no paired raster groups')
        checks={'samples':metric('RASTER','samples'),'skipped':metric('RASTER','skipped'),
                'unmeasured':metric('RASTER_COVERAGE','unmeasured_samples')}
        if any(counts[k]!=v for k,v in checks.items()) or len(measured)!=metric('RASTER_COVERAGE','measured_frames'):
            raise ValueError('group accounting disagrees with raster summary')
        return dict(status='FAIL' if 'double' in cad.values() else 'PASS',counts=dict(counts),measured_frames=len(measured),
                    cadence_groups={k:dict(v) for k,v in groups.items()},
                    pc_top={k:dict(v.most_common(15)) for k,v in pcs.items()},
                    note='Measured accounting only; gaps are not confirmed missing hardware IRQs')
    except (OSError,ValueError,TypeError,KeyError,csv.Error) as ex:return dict(status='INCOMPLETE',reason=str(ex))
def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ('log','trace','cadence'):a.add_argument(n,type=Path)
    a.add_argument('--out',type=Path);x=a.parse_args()
    r=analyze(x.log,x.trace,x.cadence);s=json.dumps(r,indent=2)+'\n'
    if x.out:x.out.write_text(s)
    print(r['status'],r.get('reason',''));return int(r['status']!='PASS')
if __name__=='__main__':raise SystemExit(main())

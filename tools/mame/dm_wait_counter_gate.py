#!/usr/bin/env python3
"""Read-only qualification of VBlank-counter observations.
An increment before the wait entry is not permission to skip that wait:
input/BIOS and raster scheduling still need independent validation.
"""
import argparse
import csv
import json
from pathlib import Path
from collections import Counter,defaultdict
from statistics import median

HEADER=('segment','frame','cycle','event','pc','counter','mask')

def analyze(cadence,trace,*,native_poll=False):
    try:
        with cadence.open(newline='') as f: cr=list(csv.DictReader(f))
        cad={(int(r['segment']),int(r['frame'])):r for r in cr}
        if not cad or len(cad)!=len(cr):raise ValueError('incomplete or duplicate cadence')
        es=defaultdict(list)
        with trace.open(newline='') as f:
            rd=csv.DictReader(f)
            if tuple(rd.fieldnames or ())!=HEADER:raise ValueError('bad wait trace header')
            for r in rd:
                if None in r or any(v is None for v in r.values()):raise ValueError('ragged wait trace')
                k=int(r['segment']),int(r['frame'])
                if k not in cad:raise ValueError('wait event outside cadence')
                event,pc,value,mask=r['event'],int(r['pc'],16),int(r['counter'],16),int(r['mask'],16)
                cycle=int(r['cycle'])
                if event not in ('update','wait','counter_write') or pc!={'update':0xe7b2,'wait':0xeaca if native_poll else 0xeac6,'counter_write':0x927a}[event] or mask!=0xffff or not 0<=value<=65535 or not 0<=cycle<=int(cad[k]['period_cycles']):
                    raise ValueError(f'unqualified wait event {event}/{pc:x}/{mask:x}')
                es[k].append((cycle,event,value))
        prev=None;elapsed=0;counter=None;opened=None;leading=trailing=0
        pairs=[];counts=Counter();current_writes=0
        for k,r in cad.items():
            if prev is None or k[0]!=prev[0]:
                if prev is not None and k[0]<=prev[0]:raise ValueError('unordered segment')
                if opened is not None:trailing+=1
                elapsed=0;counter=None;opened=None;current_writes=0
            elif k[1]!=prev[1]+1:raise ValueError('noncontiguous cadence')
            prev=k;events=es[k]
            if [x[0] for x in events]!=sorted(x[0] for x in events):raise ValueError('unordered wait trace')
            if sum(e[1]=='update' for e in events)!=int(r['updates']):raise ValueError('wait trace update count mismatch')
            for cycle,event,value in events:
                now=elapsed+cycle;counts[event]+=1
                if event=='counter_write':
                    if counter is not None and value!=(counter+1)&0xffff:raise ValueError('nonincrementing VBlank counter')
                    counter=value;current_writes+=1
                else:
                    if counter is not None and value!=counter:raise ValueError('counter read disagrees with observed write')
                    counter=value
                    if event=='update':
                        if opened is not None:raise ValueError('update before preceding wait')
                        opened=(k,now,value,current_writes)
                    else:
                        if opened is None:
                            leading+=1
                            if leading>1:raise ValueError('unpaired wait beyond leading boundary')
                            continue
                        start,t,initial,w=opened
                        n=current_writes-w
                        if (value-initial)&0xffff!=n or now<t:raise ValueError('wait counter delta mismatch')
                        pairs.append(dict(segment=k[0],update_frame=start[1],wait_frame=k[1],service_to_wait_cycles=now-t,vblank_increments=n,initial_counter=initial,wait_counter=value,wait_cycle=cycle))
                        opened=None
            elapsed+=int(r['period_cycles'])
        if opened is not None:trailing+=1
        if not pairs or abs(counts['counter_write']-sum(int(r['video_irqs']) for r in cr))>1:raise ValueError('wait trace coverage or VBlank count mismatch')
        if len(pairs)+trailing!=counts['update'] or len(pairs)+leading!=counts['wait']:raise ValueError('wait pair reconciliation failed')
        groups=Counter(x['vblank_increments'] for x in pairs)
        return dict(status='PASS',frames=len(cr),counts=dict(counts),paired=len(pairs),leading=leading,trailing=trailing,
                    vblank_crossings={str(k):v for k,v in sorted(groups.items())},
                    median_service_to_wait_cycles=median(x['service_to_wait_cycles'] for x in pairs),
                    max_service_to_wait_cycles=max(x['service_to_wait_cycles'] for x in pairs),
                    pairs=pairs,native_poll=native_poll,note='Observed counter increments before wait entry; does not establish safety of bypassing native wait')
    except (OSError,ValueError,TypeError,KeyError,csv.Error) as ex:return dict(status='INCOMPLETE',reason=str(ex))

def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('cadence',type=Path);a.add_argument('trace',type=Path);a.add_argument('--out',type=Path);a.add_argument('--native-poll',action='store_true');x=a.parse_args()
    r=analyze(x.cadence,x.trace,native_poll=x.native_poll);s=json.dumps(r,indent=2)+'\n'
    if x.out:x.out.write_text(s)
    print(r['status'],r.get('reason',r.get('vblank_crossings')));return int(r['status']!='PASS')
if __name__=='__main__':raise SystemExit(main())

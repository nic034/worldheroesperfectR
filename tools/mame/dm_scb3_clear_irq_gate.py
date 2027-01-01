#!/usr/bin/env python3
"""Independent clear-tail IRQ address/modulo and ACK-to-restore audit.
Read-only evidence, no assumptions about missing IRQs or real board timing.
The duration ends at the observed restore write, not RTE.
"""
import argparse,csv,json
from collections import Counter,defaultdict
from pathlib import Path
from statistics import median

def expected_address(pc,d3):
    if not 0xbbfc<=pc<0xbc10 or not 0<=d3<=0xffff:raise ValueError('bad clear-tail context')
    return 0x8200+(((d3+(2 if 0xbc06<=pc<0xbc0c else 0))&0xffff)>>1)

def analyze(groups,trace,cadence):
    try:
        def read(p,delimiter):
            with p.open(newline='') as f:return list(csv.DictReader(f,delimiter=delimiter))
        def key(r):return tuple(r[x] for x in ('frame','line','pc','sr','reason','written'))
        gr=[r for r in read(groups,'\t') if 0xbbfc<=int(r['pc'],16)<0xbc10]
        rows=read(trace,'\t')
        if not gr or len(gr)!=len(rows):raise ValueError('empty or incomplete matching clear-tail groups')
        cad={}
        for r in read(cadence,','):
            f,u=int(r['frame']),int(r['updates'])
            if f in cad or u<0:raise ValueError('ambiguous cadence')
            cad[f]='missed' if u==0 else 'updated' if u==1 else 'double'
        counts=Counter();classes=defaultdict(Counter);lat=defaultdict(list);errors=[]
        for g,r in zip(gr,rows):
            if key(g)!=key(r):raise ValueError('clear-tail trace order/identity mismatch')
            pc=int(r['pc'],16); d3,before,mod,count,addr,cycles,wr=map(lambda k:int(r[k]),
                ('d3','before','modulo','restore_count','restore_address','restore_cycles','written'))
            if not (0<=before<=0xffff and 0<=mod<=0xffff and wr in (0,1) and count>=0):
                raise ValueError('bad clear-tail values')
            want=expected_address(pc,d3)
            group=cad.get(int(r['frame']),'boundary')
            reason=r['reason'];counts['groups']+=1;counts[reason]+=1;classes[group]['groups']+=1;classes[group][reason]+=1
            issues=[]
            if before!=want or mod!=1:issues.append('entry address/modulo')
            if wr:
                if count!=1 or addr!=want or not 0<=cycles<=202752:issues.append('restore address/count/time')
                else:
                    counts['restored']+=1;classes[group]['restored']+=1
                    lat['all'].append(cycles);lat[group].append(cycles);lat[reason].append(cycles)
            elif (count,addr,cycles)!=(0,-1,-1):issues.append('restore without floor write')
            else:counts['skipped']+=1;classes[group]['skipped']+=1
            if issues:
                errors.append(dict(frame=int(r['frame']),line=int(r['line']),pc=r['pc'],expected=want,
                                   actual=before,modulo=mod,restore=addr,count=count,issues=issues))
        if not counts['restored']:raise ValueError('no measured restores')
        return dict(status='FAIL' if errors or 'double' in cad.values() else 'PASS',counts=dict(counts),
                    classes={k:dict(v) for k,v in classes.items()},
                    ack_to_restore={k:dict(n=len(v),median=median(v),max=max(v)) for k,v in lat.items()},
                    errors=errors,note='ACK-to-address-restore only, not inclusive IRQ CPU occupancy')
    except (OSError,ValueError,TypeError,KeyError,csv.Error) as ex:return dict(status='INCOMPLETE',reason=str(ex))
def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ('groups','trace','cadence'):a.add_argument(n,type=Path)
    a.add_argument('--out',type=Path);x=a.parse_args()
    r=analyze(x.groups,x.trace,x.cadence);s=json.dumps(r,indent=2)+'\n'
    if x.out:x.out.write_text(s)
    print(r['status'],r.get('reason',r.get('counts')));return int(r['status']!='PASS')
if __name__=='__main__':raise SystemExit(main())

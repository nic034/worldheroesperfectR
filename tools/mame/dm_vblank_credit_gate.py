#!/usr/bin/env python3
"""Qualify actual native wait-stack balance or diagnostic one-read interventions.
Never equate this local accounting with graphical/gameplay/release validation.
"""
import argparse
import csv
import json
import re
from pathlib import Path
from dm_wait_counter_gate import analyze as wait_analyze

def analyze(cadence,trace,credit,log,*,native=False,require_eligible=False):
    try:
        w=wait_analyze(cadence,trace,native_poll=native)
        if w['status']!='PASS':raise ValueError('counter audit: '+w.get('reason','unknown'))
        with cadence.open(newline='') as f:cr=list(csv.DictReader(f))
        cad={(int(r['segment']),int(r['frame'])):r for r in cr}
        doubles=sum(int(r['updates'])>1 for r in cr)
        pairs={(p['segment'],p['wait_frame'],p['wait_cycle']):p for p in w['pairs']}
        if len(pairs)!=len(w['pairs']):raise ValueError('duplicate wait pair key')
        credits=[];fallbacks=0;seen=set();rows=0;eligible_reads=0;natural_crossings=0
        with credit.open(newline='') as f:
            rd=csv.DictReader(f)
            fields=('segment','frame','cycle','snapshot','actual')
            native_fields=fields+('poll','sp_entry','sp_poll','fallback','bios_mode','input1','input2','hitstop1','hitstop2')
            diagnostic_fields=fields+('bios_mode','input1','input2','hitstop1','hitstop2')
            allowed=((native_fields+('eligible_read',),) if require_eligible else (native_fields,native_fields+('eligible_read',))) if native else (fields,diagnostic_fields)
            if tuple(rd.fieldnames or ()) not in allowed:
                raise ValueError('bad credit header')
            for r in rd:
                if None in r or any(v is None for v in r.values()):raise ValueError('ragged credit row')
                k=int(r['segment']),int(r['frame']),int(r['cycle'])
                if k not in pairs or k in seen:raise ValueError('credit not uniquely tied to observed wait')
                seen.add(k);rows+=1;p=pairs[k]
                snap,actual=int(r['snapshot'],16),int(r['actual'],16)
                if (snap,actual)!=(p['initial_counter'],p['wait_counter']):raise ValueError('credit counters disagree with paired wait')
                if native:
                    sp1,sp2=int(r['sp_entry'],16),int(r['sp_poll'],16)
                    if sp1!=sp2 or not (0x100000<=sp1<0x110000) or sp1%2:
                        raise ValueError('native wait stack imbalance')
                    fallback=int(r['fallback']);poll=int(r['poll'],16)
                    read=int(r.get('eligible_read',-1))
                    if not -1<=read<=0xffff:raise ValueError('invalid single-read sample')
                    if read>=0:
                        eligible_reads+=1
                        if fallback>=0:
                            if fallback!=read:raise ValueError('single-read fallback lost original sample')
                            if read==snap and p['vblank_increments']==1 and (actual-snap)&0xffff==1:natural_crossings+=1
                        elif read!=actual or (read-snap)&0xffff!=1:
                            raise ValueError('single-read credit lacks elapsed VBlank evidence')
                    elif require_eligible and fallback<0:raise ValueError('missing single-read credit sample')
                    if fallback>=0:
                        if poll!=fallback:raise ValueError('native fallback poll does not match loaded counter')
                        fallbacks+=1
                        continue
                    if fallback!=-1 or poll!=snap:raise ValueError('native credit poll wrong')
                if p['vblank_increments']!=1 or (actual-snap)&0xffff!=1:
                    raise ValueError('credit without exactly one elapsed VBlank')
                if cad[k[:2]]['stage']!='16':raise ValueError('credit outside stage16')
                if 'bios_mode' in r and int(r['bios_mode'],16)!=0x80:
                    raise ValueError('credit outside observed MVS BIOS mode')
                credits.append(dict(segment=k[0],frame=k[1],cycle=k[2],snapshot=snap,actual=actual,
                                    update_frame=p['update_frame'],wait_frame=p['wait_frame']))
        if native:
            if rows!=len(pairs):raise ValueError('native first-poll coverage differs from wait pairs')
        else:
            ss=re.findall(r'^VBLANK_CREDIT_SUMMARY count=(\d+)$',log.read_text(),re.M)
            if len(ss)!=1 or int(ss[0])!=rows:raise ValueError('credit count differs from log')
        return dict(status='FAIL' if doubles else 'PASS',native=native,frames=len(cr),double_update_frames=doubles,
                    paired_waits=w['paired'],credit_count=len(credits),fallbacks=fallbacks,rows=rows,credits=credits,eligible_reads=eligible_reads,natural_crossings=natural_crossings,
                    note='Native accounting only; diagnostic interventions are never release eligible')
    except (OSError,ValueError,TypeError,KeyError,csv.Error) as ex:return dict(status='INCOMPLETE',reason=str(ex))
def main():
    a=argparse.ArgumentParser(description=__doc__)
    for n in ('cadence','trace','credit','log'):a.add_argument(n,type=Path)
    a.add_argument('--native',action='store_true');a.add_argument('--out',type=Path);x=a.parse_args()
    r=analyze(x.cadence,x.trace,x.credit,x.log,native=x.native);s=json.dumps(r,indent=2)+'\n'
    if x.out:x.out.write_text(s)
    print(r['status'],r.get('reason',r.get('credit_count')));return int(r['status']!='PASS')
if __name__=='__main__':raise SystemExit(main())

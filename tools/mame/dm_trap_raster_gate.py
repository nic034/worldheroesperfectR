#!/usr/bin/env python3
"""Qualify the four directed trap replay logs, not the physical hardware.

A mechanical PASS and a bare RASTER_RESULT PASS are not sufficient: the
floor must be measured and stay within the existing 8 px envelope.
"""
import argparse
import json
from pathlib import Path
import re

CASES = [(stage, system, bios) for stage in ('17','19')
         for system,bios in [('aes','japan'),('neogeo','euro')]]

def analyze(path, stage):
    if not path.is_file():
        return dict(status='INCOMPLETE', reason='missing log')
    lines=path.read_text(errors='replace').splitlines()
    def unique(prefix):
        found=[line for line in lines if line.startswith(prefix)]
        if len(found)!=1: raise ValueError(f'expected one {prefix.strip()} record')
        return found[0]
    def fields(line):
        return {key:int(value) for key,value in re.findall(r'(\w+)=(\d+)',line)}
    try:
        w=unique('WHPR_RESULT ')
        r=unique('RASTER_RESULT ')
        f=fields(unique('RASTER samples='))
        c=fields(unique('RASTER_COVERAGE '))
        v=fields(unique('RASTER_VRAM '))
        p=fields(unique('RASTER_PALETTE '))
        timing=unique('RASTER_TIMING ')
        t=fields(timing)
        reload=re.search(r'timer_reload=([0-9a-f,]+)(?:\s|$)',timing)
        if not reload: raise ValueError('missing timer reload')
        t['timer_reload']=reload.group(1)
        rm=fields(r); rm.pop('stage',None)
        if w not in (f'WHPR_RESULT trap_{stage} PASS',f'WHPR_RESULT trap_{stage} FAIL'):
            raise ValueError('wrong mechanical replay')
        if not re.match(fr'RASTER_RESULT (PASS|FAIL) stage={stage} reset=[01]$',r):
            raise ValueError('wrong raster replay')
        events=[line for line in lines if line.startswith(('TRAP_STATE ','TRAP f'))]
        hits=sum(bool(re.match(r'^TRAP_STATE f\d+ J[12] attaque=099[01] ',line)) for line in events)
        if (hits<1 or f['samples']<=0 or c['measured_frames']<1200 or
            not t['max_ack_to_write'] or not v['next_address']+v['next_data'] or
            any('[LUA ERROR]' in line for line in lines)):
            raise ValueError('incomplete trap or raster observations')
        reasons=[]
        if w.endswith('FAIL'): reasons.append('mechanical assertions failed')
        if not r.startswith('RASTER_RESULT PASS '): reasons.append('raster assertions failed')
        if f['max_px']>8 or f['bad_frames_gt8']: reasons.append('floor exceeds 8 px envelope')
        if f['outside_table_writes'] or rm['reset'] or v['bad_resumes'] or p['reserved_attr_writes']:
            reasons.append('invalid VRAM, palette or reset')
        return dict(status='OPEN' if reasons else 'WITHIN_BOUND', reasons=reasons,
                    hits=hits, events=events, **(f|c|v|p|t|rm))
    except (ValueError,KeyError) as exc:
        return dict(status='INCOMPLETE', reason=str(exc))

def compare(before,after):
    """Preserve matched gameplay and reference quality, not just 8px."""
    if 'events' not in before or 'events' not in after:
        return {'status':'INCOMPLETE','reasons':['missing complete replay']}
    if (before['events']!=after['events'] or before['measured_frames']!=after['measured_frames']):
        return {'status':'INCOMPLETE','reasons':['changed trap events or measured frame count', *after.get('reasons',[])]}
    reasons=[]
    if after['status']!='WITHIN_BOUND': reasons.extend(after.get('reasons', ['absolute gate failed']))
    if before['timer_reload']!=after['timer_reload']: reasons.append('timer reload changed')
    for key in ('max_px','bad_frames_gt8','max_ack_to_write','unmeasured_samples','bad_resumes','outside_table_writes','reserved_attr_writes','reset'):
        if after[key]>before[key]: reasons.append(key+' increased')
    return {'status':'REGRESSION' if reasons else 'PASS','reasons':reasons}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('replays', type=Path)
    parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--baseline',type=Path)
    parser.add_argument('--stage',choices=['17','19'],action='append')
    args=parser.parse_args()
    rows=[]
    for stage,system,bios in CASES:
        if args.stage and stage not in args.stage: continue
        relative=Path(f'{system}-{bios}-{stage}')/f'trap_{stage}.log'
        after=analyze(args.replays/relative,stage)
        if args.baseline:
            before=analyze(args.baseline/relative,stage)
            row=dict(before=before,after=after,**compare(before,after))
        else: row=after
        rows.append(dict(stage=stage,system=system,bios=bios,**row))
    args.out.write_text(json.dumps(rows,indent=2)+'\n')
    for row in rows:
        print(row['stage'],row['system'],row['bios'],row['status'],row.get('max_px'),row.get('reasons',row.get('reason','')))
    return 0 if all(row['status']==('PASS' if args.baseline else 'WITHIN_BOUND') for row in rows) else 1

if __name__=='__main__': raise SystemExit(main())

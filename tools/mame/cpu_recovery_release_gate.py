#!/usr/bin/env python3
"""Fail-closed, isolated CPU recovery regression gate (not a cadence optimization gate)."""
import argparse,json,re
from pathlib import Path
from dm_raster_release_gate import compare,load_runs,gameplay_paths,SETTINGS
from dm_combat_equivalence_gate import compare as gameplay

def recovery(log,expect,attempts,recovered,victim):
    s=log.read_text();matches=re.findall(r'^RECOVERY_RESULT PASS reason=(\w+) victim=(\d+) attempts=(\d+) recovered=(\d+) falls=(\d+) frames=(\d+)$',s,re.M)
    if len(matches)!=1:raise ValueError(f'{log}: absent or ambiguous successful recovery result')
    reason,v,a,r,f,frames=matches[0];actual=(reason,int(v),int(a),int(r))
    if actual!=(expect,victim,attempts,recovered):raise ValueError(f'{log}: unexpected recovery disposition {actual}')
    return dict(reason=reason,victim=int(v),attempts=int(a),recovered=int(r),falls=int(f),frames=int(frames))

def find_success(dirs,key):
    matches=[]
    for folder in dirs:
        d=json.loads((folder/'results.json').read_text())
        for row in d['results']:
            if tuple(row[k] for k in ('profile','mode','stage','case','side'))==key and row.get('status')=='PASS' and row.get('attempt')==0:
                matches.append(folder)
    if len(matches)!=1:raise ValueError(f'{key}: expected one completed zero-offset replay, found {len(matches)}')
    return matches[0]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--before',action='append',type=Path,required=True);p.add_argument('--after',action='append',type=Path,required=True);p.add_argument('--scenes',type=Path,required=True);p.add_argument('--pans',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();rows=[];rec={}
    for profile in ('aes:japan','neogeo:euro'):
        for stage in ('16','19'):
            k=(profile,'dm',stage,'kidd-upper',1);bd=find_success(a.before,k);ad=find_success(a.after,k)
            bi,b=load_runs([bd],[k]);ai,c=load_runs([ad],[k]);before=b[k];after=c[k]
            if bi[1]!=ai[1]:raise ValueError('Replay settings changed')
            eq=gameplay(gameplay_paths([bd],[k])[k],gameplay_paths([ad],[k])[k]);reasons=compare(before,after,before)
            if eq['status']!='PASS':reasons.append('gameplay equivalence failed')
            if reasons:raise ValueError(f'{k}: {reasons}')
            rows.append(dict(case=k,before=before,after=after,gameplay=eq['status']))
    for system in ('aes','neogeo'):
        for label in ('before','after'):
            log=a.scenes/f'CPU-{system}-11-2-0-{label}'/'run.log'
            rec[f'{system}-{label}']=recovery(log,'third_fall_and_next_match',1 if label=='before' else 3,0 if label=='before' else 2,2)
    for mash in (0,1):
        for label in ('before','after'):
            rec[f'human-{mash}-{label}']=recovery(a.scenes/f'CPU-aes-11-1-{mash}-{label}'/'run.log','human_input_control' if mash else 'no_recovery_control',1,mash,1)
        if rec[f'human-{mash}-before']!=rec[f'human-{mash}-after']:raise ValueError('Human recovery timing changed')
    pans=json.loads(a.pans.read_text());expected={(s,b,m) for s,b in [('aes','japan'),('neogeo','euro')] for m in ('standard','turbo')}
    if {(r['system'],r['bios'],r['speed']) for r in pans}!=expected or len(pans)!=4 or any(r['stage']!='1c' or r['status']!='PASS' for r in pans):raise ValueError('Incomplete stage 1C four-profile pan gate')
    result=dict(status='PASS',ordinary_combat=rows,recovery=rec,stage1c_pan=pans,note='Directed KO fixture; no natural probability, whole campaign or physical acceptance claim; historical strict cadence objective remains open.')
    a.out.write_text(json.dumps(result,indent=2)+'\n');print('PASS: 4 combat comparisons, 8 recovery controls, 4 pan comparisons')
if __name__=='__main__':main()

#!/usr/bin/env python3
"""Fail closed if a matched MAME combat replay regresses its reference metrics.

Inputs are report JSON files from test_combat_performance.py. This comparator
does not run, patch, or distribute a game ROM. A passing comparison only
qualifies the supplied matched scenario set and measured fields.
"""
import argparse
import json
import math
from pathlib import Path

CONFIG=('mame_version','target_video_hz','mirror','defense','turbo_movement',
        'native_turbo','packed_palettes')
KEY=('case','profile','mode','stage','side')
COUNTS=('zero_update_frames','double_update_frames','frames_without_video_irq_ack',
        'zero_update_special_frames')
TIMING=('p95_update_offset_cycles','max_update_offset_cycles')


def require(ok,message):
    if not ok:raise ValueError(message)


def metric(x):
    return type(x) in (int,float) and math.isfinite(x) and x>=0


def merge(reports):
    require(bool(reports),'no replay reports')
    first=reports[0]
    require(all(k in first for k in (*CONFIG,'rom_sha256')),'missing report configuration')
    require(isinstance(first['rom_sha256'],str) and len(first['rom_sha256'])==64
            and all(c in '0123456789abcdef' for c in first['rom_sha256']),'invalid ROM digest')
    merged={k:first[k] for k in (*CONFIG,'rom_sha256')}
    rows={}
    for report in reports:
        require(all(k in report and report[k]==merged[k] for k in merged),
                'inconsistent emulator, replay configuration or ROM within report group')
        require(isinstance(report.get('results'),list),'missing replay result rows')
        for row in report['results']:
            require(all(k in row for k in (*KEY,'status','frames','fighter','special_states',*COUNTS,*TIMING)),
                    'incomplete replay result')
            key=tuple(row[k] for k in KEY)
            require(all(isinstance(k,str) and k for k in key[:-1]) and type(key[-1]) is int and key[-1] in (1,2),
                    'invalid replay key')
            require(key not in rows,'duplicate replay key')
            require(row['status']=='PASS' and type(row['frames']) is int and row['frames']>0
                    and type(row['fighter']) is int and row['fighter']>0
                    and isinstance(row['special_states'],list) and bool(row['special_states'])
                    and all(isinstance(k,str) for k in row['special_states']),'invalid or failed replay')
            require(all(type(row[k]) is int and 0<=row[k]<=row['frames'] for k in COUNTS)
                    and all(metric(row[k]) for k in TIMING)
                    and row[TIMING[0]]<=row[TIMING[1]],'invalid replay metrics')
            rows[key]=row
    require(rows,'no replay result rows')
    merged['results']=[rows[k] for k in sorted(rows)]
    return merged


def compare(baseline,candidate,*,allow_subset=False):
    """Zero tolerance for missed updates and tail latency; no silent omissions.

    ROM digests are recorded but may differ across revisions. Different
    intentional gameplay/state changes require separate explicit new baselines.
    """
    base=merge(baseline);new=merge(candidate)
    require(all(base[k]==new[k] for k in CONFIG),'replay configurations differ')
    bm={tuple(r[k] for k in KEY):r for r in base['results']}
    nm={tuple(r[k] for k in KEY):r for r in new['results']}
    require(set(nm)<=set(bm),'unexpected candidate scenario')
    require(allow_subset or set(nm)==set(bm),'candidate omitted baseline scenarios')
    results=[]
    for key in sorted(nm):
        before,after=bm[key],nm[key]
        differences=[{'field':k,'baseline':before[k],'candidate':after[k]}
                     for k in ('frames','fighter','special_states') if before[k]!=after[k]]
        regressions=[{'field':k,'baseline':before[k],'candidate':after[k]}
                     for k in (*COUNTS,*TIMING) if after[k]>before[k]]
        results.append({'scenario':dict(zip(KEY,key)),'status':'FAIL' if differences or regressions else 'PASS',
                        'mismatched_execution':differences,'regressions':regressions})
    return {'status':'PASS' if all(r['status']=='PASS' for r in results) else 'FAIL',
            'baseline_rom_sha256':base['rom_sha256'],'candidate_rom_sha256':new['rom_sha256'],
            'baseline_scenarios':len(bm),'compared_scenarios':len(nm),'subset':len(nm)!=len(bm),
            'results':results}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline',type=Path,action='append',required=True)
    parser.add_argument('--candidate',type=Path,action='append',required=True)
    parser.add_argument('--allow-subset',action='store_true',help='Explicitly qualify only supplied subset')
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    def read(paths):return [json.loads(p.read_text()) for p in paths]
    try:
        report=compare(read(args.baseline),read(args.candidate),allow_subset=args.allow_subset)
    except (ValueError,OSError,TypeError,KeyError) as exc:
        report={'status':'FAIL','error':str(exc)}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(report['status'],report.get('compared_scenarios',0),flush=True)
    return int(report['status']!='PASS')

if __name__=='__main__':raise SystemExit(main())

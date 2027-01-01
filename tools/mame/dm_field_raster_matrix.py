#!/usr/bin/env python3
"""Compare directed raster pans before/after a WHPR field correction.

Accepts two locally prepared software sets and the owner's BIOS directory.
No ROMs are downloaded. Each run uses test_modes.py's native input replay
and read-only raster diagnostics. Existing failure is not a release pass.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
import re
import sys
import test_modes as tm

PROFILES = [('aes','japan','standard'), ('aes','japan','turbo'),
            ('neogeo','euro','standard'), ('neogeo','euro','turbo')]
DEFAULT_STAGES = ('16','17','18','19','1b','1c')


def analyze_log(path):
    if not path.is_file():
        return {'valid':False,'error':'missing log'}
    lines=path.read_text(errors='replace').splitlines()
    def last(prefix):
        return next((s for s in reversed(lines) if s.startswith(prefix)), '')
    def metrics(line):
        return {key:int(value) for key,value in re.findall(r'(\w+)=(\d+)',line)}
    w=last('WHPR_RESULT ')
    r=last('RASTER_RESULT ')
    f=last('RASTER_FLOOR_RESULT ')
    v=last('RASTER_VRAM ')
    timing=last('RASTER_TIMING ')
    coverage=last('RASTER_COVERAGE ')
    cm=metrics(coverage)
    tm=metrics(timing)
    reload=re.search(r'timer_reload=([0-9a-f,]+)',timing)
    required={'max_px','bad_frames_gt8','outside_table_writes','measured_frames','samples'}
    fm=metrics(f);rm=metrics(r);vm=metrics(v)
    valid=bool(w and r and f and v and required<=fm.keys() and
               'reset' in rm and 'bad_resumes' in vm and fm['measured_frames']>=1021 and
               reload and tm.get('max_ack_to_write',0)>0 and fm['samples']>0 and
               sum(line.startswith('RASTER_COVERAGE ') for line in lines)==1 and
               cm.get('measured_frames')==fm['measured_frames'] and
               'unmeasured_samples' in cm)
    return dict(valid=valid, decor_pass=w.endswith(' PASS'),
                raster_pass=r.startswith('RASTER_RESULT PASS '),
                floor_pass=f.startswith('RASTER_FLOOR_RESULT PASS '),
                timer_reload=reload.group(1) if reload else None,
                **(fm | rm | vm | cm | {k:v for k,v in tm.items() if k=='max_ack_to_write'}))


def compare(before,after):
    if not before.get('valid') or not after.get('valid'):
        return 'INCOMPLETE'
    if any(after.get(key,False) is False and before.get(key,False) is True
           for key in ('decor_pass','raster_pass','floor_pass')):
        return 'REGRESSION'
    if any(after[k] > before[k] for k in ('reset','bad_resumes','outside_table_writes','bad_frames_gt8','max_px')):
        return 'REGRESSION'
    if (after['unmeasured_samples'] > before['unmeasured_samples'] or
            after['measured_frames'] != before['measured_frames']):
        return 'REGRESSION'
    if (after['timer_reload'] != before['timer_reload'] or
        after['max_ack_to_write'] > before['max_ack_to_write']):
        return 'REGRESSION'
    passed=(after['decor_pass'] and after['raster_pass'] and after['floor_pass']
            and not any(after[k] for k in ('reset','bad_resumes','outside_table_writes','bad_frames_gt8')))
    if not passed:
        return 'OPEN'
    return 'PASS'


def cases(stages):
    return [(stage,*profile) for stage in stages for profile in PROFILES]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mame')
    parser.add_argument('--before',type=Path)
    parser.add_argument('--after',type=Path)
    parser.add_argument('--bios-dir',type=Path)
    parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--stages',nargs='+',default=DEFAULT_STAGES)
    parser.add_argument('--workers',type=int,default=4)
    parser.add_argument('--analyze-only',action='store_true')
    parser.add_argument('--before-label',default='before')
    parser.add_argument('--after-label',default='after')
    args=parser.parse_args()
    args.out=args.out.resolve()
    args.out.mkdir(parents=True,exist_ok=True)
    combos=cases(args.stages)
    def location(label,case):
        stage,system,bios,speed=case
        return args.out / ('-'.join((label,system,bios,speed,stage)))
    if not args.analyze_only:
        for option in ('mame','before','after','bios_dir'):
            if not getattr(args,option): parser.error(f'--{option.replace("_","-")} is required to run')
        dirs={args.before_label:args.before.resolve(),args.after_label:args.after.resolve()}
        def run(task):
            label,case=task
            stage,system,bios,speed=case
            rom=dirs[label];out=location(label,case)
            out.mkdir(parents=True,exist_ok=True)
            err=tm.run_scenario('decor_'+stage,args.mame,
                f'{rom};{args.bios_dir.resolve()}',out,240,
                tm.raster_pc_in_release(rom/'whpdm.zip'),hashpath=rom,
                system=system,bios=bios,stage_banks=tm.COMPACT_STAGE_BANKS,
                extra_env={'WHPR_PACKED_PALETTES':'1'},
                background_speed=speed,packed_palettes=True)
            print(label,case,err or 'PASS',flush=True)
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(run,[(l,c) for c in combos for l in dirs]))
    rows=[]
    for case in combos:
        stage,system,bios,speed=case
        before=analyze_log(location(args.before_label,case)/f'decor_{stage}.log')
        after=analyze_log(location(args.after_label,case)/f'decor_{stage}.log')
        status=compare(before,after)
        rows.append(dict(stage=stage,system=system,bios=bios,speed=speed,status=status,before=before,after=after))
    (args.out/'field_matrix.json').write_text(json.dumps(rows,indent=2)+'\n')
    with (args.out/'field_matrix.tsv').open('w',newline='') as f:
        writer=csv.writer(f,delimiter='\t')
        writer.writerow(['stage','system','bios','speed','status','before_max_px','after_max_px','before_bad_resumes','after_bad_resumes','before_max_ack_to_write','after_max_ack_to_write'])
        for row in rows:
            writer.writerow([row[k] for k in ('stage','system','bios','speed','status')]+
                            [row[s].get(k,'') for k in ('max_px','bad_resumes','max_ack_to_write') for s in ('before','after')])
    counts={status:sum(r['status']==status for r in rows) for status in ('PASS','OPEN','REGRESSION','INCOMPLETE')}
    print(json.dumps(counts,sort_keys=True))
    return 0 if counts['PASS']==len(rows) else 1

if __name__=='__main__': sys.exit(main())

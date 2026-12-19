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


def extended_metrics(row, *, phase_gate, raster_gate):
    """Return additional qualified metrics; missing observers fail closed.

    The caller opts in to preserve compatibility with older reports, which
    legitimately do not contain the phase trace or the raster observer.
    """
    metrics={}
    if phase_gate:
        traces=row.get('phases')
        require(isinstance(traces,dict),'missing phase observer')
        require(type(traces.get('frames')) is int and traces['frames']==row['frames']
                and type(traces.get('event_count')) is int and traces['event_count']>0,
                'incomplete phase coverage')
        gap=traces.get('max_update_interval_cycles')
        require(type(gap) is int and gap>0,'missing or invalid update interval')
        peaks=[]
        for name,count in (('updated',row['frames']-row['zero_update_frames']),
                           ('missed',row['zero_update_frames'])):
            section=traces.get(name)
            if not count:
                require(section is None,'unexpected phase partition')
                continue
            require(isinstance(section,dict) and type(section.get('frames')) is int
                    and section['frames']==count,'incomplete phase partition')
            peak=section.get('max_single_ack_to_write_cycles')
            require(type(peak) is int and peak>=0,'invalid ACK-to-write timing')
            peaks.append(peak)
        metrics['max_update_interval_cycles']=gap
        metrics['max_single_ack_to_write_cycles']=max(peaks)
    if raster_gate:
        raster=row.get('raster')
        require(isinstance(raster,dict),'missing raster observer')
        for field in ('max_px','bad_frames_gt8','outside_table_writes','skipped','measured_frames','samples'):
            require(type(raster.get(field)) is int and raster[field]>=0,
                    f'missing or invalid raster metric: {field}')
        require(raster['measured_frames']*5>=row['frames']*4 and raster['samples']>0,
                'incomplete raster coverage')
        require(raster['outside_table_writes']==0,'out-of-table floor write')
        for field in ('max_px','bad_frames_gt8','skipped','outside_table_writes'):
            metrics['raster.'+field]=raster[field]
        # Negate coverage so the same comparison rejects a decrease.
        metrics['raster.measured_frames_reduction']=-raster['measured_frames']
        if 'reserved_palette_writes' in raster:
            require(type(raster['reserved_palette_writes']) is int
                    and raster['reserved_palette_writes']==0,'reserved palette write')
            metrics['raster.reserved_palette_writes']=0
    return metrics


def compare(baseline,candidate,*,allow_subset=False,phase_gate=False,raster_gate=False):
    """Zero tolerance for missed updates and tail latency; no silent omissions.

    ROM digests are recorded but may differ across revisions. Different
    intentional gameplay/state changes require separate explicit new baselines.
    """
    base=merge(baseline);new=merge(candidate)
    require(all(base[k]==new[k] for k in CONFIG),'replay configurations differ')
    if phase_gate:
        require(all(r.get('phase_trace') is True for r in (*baseline,*candidate)),
                'phase gate requires explicitly traced reports')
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
        extra_before=extended_metrics(before,phase_gate=phase_gate,raster_gate=raster_gate)
        extra_after=extended_metrics(after,phase_gate=phase_gate,raster_gate=raster_gate)
        require(extra_before.keys()==extra_after.keys(),'observer coverage/configuration differs')
        for field in extra_before:
            a,b=extra_before[field],extra_after[field]
            if b>a:
                if field=='raster.measured_frames_reduction':
                    regressions.append({'field':'raster.measured_frames','baseline':-a,'candidate':-b})
                else:
                    regressions.append({'field':field,'baseline':a,'candidate':b})
        results.append({'scenario':dict(zip(KEY,key)),'status':'FAIL' if differences or regressions else 'PASS',
                        'mismatched_execution':differences,'regressions':regressions})
    return {'status':'PASS' if all(r['status']=='PASS' for r in results) else 'FAIL',
            'baseline_rom_sha256':base['rom_sha256'],'candidate_rom_sha256':new['rom_sha256'],
            'baseline_scenarios':len(bm),'compared_scenarios':len(nm),'subset':len(nm)!=len(bm),
            'phase_gate':phase_gate,'raster_gate':raster_gate,
            'results':results}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline',type=Path,action='append',required=True)
    parser.add_argument('--candidate',type=Path,action='append',required=True)
    parser.add_argument('--allow-subset',action='store_true',help='Explicitly qualify only supplied subset')
    parser.add_argument('--phase-gate',action='store_true',help='Require phase traces; reject longer update intervals or IRQ ACK-to-write maxima')
    parser.add_argument('--raster-gate',action='store_true',help='Require raster integrity, nondecreasing measured frames and no increase in floor errors/skips')
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    def read(paths):return [json.loads(p.read_text()) for p in paths]
    try:
        report=compare(read(args.baseline),read(args.candidate),allow_subset=args.allow_subset,
                       phase_gate=args.phase_gate,raster_gate=args.raster_gate)
    except (ValueError,OSError,TypeError,KeyError) as exc:
        report={'status':'FAIL','error':str(exc)}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(report['status'],report.get('compared_scenarios',0),flush=True)
    return int(report['status']!='PASS')

if __name__=='__main__':raise SystemExit(main())

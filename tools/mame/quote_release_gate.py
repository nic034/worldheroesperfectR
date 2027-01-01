#!/usr/bin/env python3
"""Independent, fail-closed regression gate for a data-only quote margin fix.

Does not replace or lower the existing cadence optimization gate. Any
measured combat change, even an improvement, fails this isolated data gate.
"""
import argparse
import json
from pathlib import Path
from dm_combat_equivalence_gate import compare
from dm_field_scene_check import quote_delta

TRACE_FILES=('frames.csv','cadence.csv','cadence-phases.csv','floor_errors.tsv',
             'raster-groups.tsv','raster_context.tsv','vram_resume_errors.tsv')
CASES=(('cadence','16','neogeo:euro'),('cadence-aes','16','aes:japan'),
       ('cadence19','19','aes:japan'),('cadence19','19','neogeo:euro'))


def require(ok,message):
    if not ok: raise ValueError(message)


def exact_traces(before,after):
    for name in TRACE_FILES:
        a=(before/name).read_bytes(); b=(after/name).read_bytes()
        require(bool(a) and a==b,'Missing or different trace: '+name)
    return {name:True for name in TRACE_FILES}


def unique_result(folder,stage,profile):
    data=json.loads((folder/'results.json').read_text())
    require(data['mame_version'].startswith('0.276'),'Unexpected runtime')
    require(data['defense']=='neutral' and data['phase_trace'] and data['raster_gap_trace'] and data['packed_palettes'],'Required observers absent')
    rows=[r for r in data['results'] if (r['stage'],r['profile'],r['case'],r['mode'],r['side'])==(stage,profile,'kidd-upper','dm',1)]
    require(len(rows)==1,'Incomplete or duplicate scenario')
    row=rows[0];require(row['status']=='PASS' and row['frames']==1198 and row['double_update_frames']==0,'Incomplete replay or double update')
    require(row['raster_gap_audit']['status']=='PASS' and row['raster_context']['status']=='PASS','Raster audit failed')
    out=(folder/row['log']).resolve();require(out.is_relative_to(folder.resolve()),'Invalid trace path')
    return row,out


def qualify(root):
    rows=[]
    for loc,stage,profile in CASES:
        a,ap=unique_result(root/loc/'Stable',stage,profile)
        b,bp=unique_result(root/loc/'QuoteOnly',stage,profile)
        require(a==b,'Combat metrics differ in '+stage+' '+profile)
        eq=exact_traces(ap,bp);gameplay=compare(ap/'frames.csv',bp/'frames.csv')
        require(gameplay['status']=='PASS','Gameplay differs')
        rows.append(dict(stage=stage,profile=profile,metrics=a,exact_trace_equality=eq,gameplay=gameplay))
    visual={}
    for mode in ('dm','normal'):
        a=root/'quote'/('Stable-'+mode);b=root/'quote'/('QuoteOnly-'+mode)
        state=(a/'states.tsv').read_bytes();require(bool(state) and state==(b/'states.tsv').read_bytes(),'Transition-state sequence differs')
        result=quote_delta(a,b);require(result['captures']==550,'Incomplete capture schedule')
        visual[mode]=result
    return {'status':'PASS','purpose':'Independent data-only quote correction; historical cadence target remains open','cadence':rows,'visual':visual}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('root',type=Path);parser.add_argument('--out',type=Path,required=True);args=parser.parse_args()
    try: result=qualify(args.root)
    except (ValueError,OSError,KeyError) as exc:parser.exit(1,f'FAIL: {exc}\n')
    args.out.write_text(json.dumps(result,indent=2)+'\n');print('PASS: 4 exact combat traces; 550 DM and 550 Normal capture pairs; no cadence target change.')

if __name__=='__main__':main()

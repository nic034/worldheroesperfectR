#!/usr/bin/env python3
"""Fail-closed comparison of directed field replays, using local captures only."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

def read(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))

def require(ok, message):
    if not ok:
        raise ValueError(message)

def quote_delta(before, after, pattern='*.png'):
    from PIL import Image, ImageChops
    a={p.name for p in before.glob(pattern)}
    b={p.name for p in after.glob(pattern)}
    require(a and a==b,'Capture schedules differ or are empty')
    modified=[]
    for name in sorted(a):
        with Image.open(before/name) as x,Image.open(after/name) as y:
            x=x.convert('RGB');y=y.convert('RGB')
            require(x.size==y.size==(320,224),'Unexpected capture geometry')
            diff=ImageChops.difference(x,y)
            box=diff.getbbox()
            if box:
                require(box[0]>=304 and box[1]>=152 and box[2]<=320 and box[3]<=216,
                        'Unexpected pixel delta in '+name)
                require(y.crop((304,152,320,216)).getextrema()==((0,0),(0,0),(0,0)),
                        'Margin is not black in '+name)
                modified.append(dict(name=name,box=box))
    require(modified,'No positive quote correction observed')
    return dict(captures=len(a),changes=modified)

def mesh_geometry(rows):
    groups=defaultdict(list)
    for r in rows:groups[int(r['t'])].append(r)
    require(len(groups)>=1099,'Insufficient geometry coverage')
    bad=0
    for t,rr in groups.items():
        require([int(r['column']) for r in rr]==list(range(1,22)),'Incomplete geometry frame')
        count=[0]*320;last=width=0
        for r in rr:
            a,b,c=(int(r[k],16) for k in ('scb2','scb3','scb4'))
            w=(a>>8&15)+1
            x=(last+width)%512 if b&64 else c>>7
            last=x;width=w
            if b&63:
                for j in range(w):
                    pos=(x+j)%512
                    if pos<320:count[pos]+=1
        bad+=any(n!=1 for n in count)
    return dict(frames=len(groups),bad_coverage_frames=bad)

def mesh_metrics(directory):
    a=read(directory/'scene.csv')
    require(len(a)>=1099 and all(r['stage']=='1c' for r in a),'Missing Mesh fight')
    intervals=[]
    for first,last in ((1,420),(421,800),(801,1099)):
        rows=a[first-1:last]
        intervals.append(dict(first=first,last=last,**{
            k:sum(x[k]!=y[k] for x,y in zip(rows,rows[1:]))
            for k in ('layer','SCB1_X','SCB1_Y')}))
    phase_errors=sum((int(r['layer'])+int(r['SCB1_X']))%512 not in (1,337) for r in a)
    return dict(frames=len(a),intervals=intervals,phase_errors=phase_errors,
                geometry=mesh_geometry(read(directory/'mesh-columns.csv')))

def mesh_pair(before,after):
    a=mesh_metrics(before);b=mesh_metrics(after)
    require(a['intervals'][0]['SCB1_X']==0 and a['intervals'][0]['layer']>400,
            'No positive frozen-background reproduction')
    require(b['phase_errors']==0 and b['geometry']['bad_coverage_frames']==0,
            'Sky phase or column coverage regressed')
    for x,y in zip(a['intervals'],b['intervals']):
        require(y['layer']==x['layer'] and y['SCB1_X']==y['layer'] and y['SCB1_Y']==x['SCB1_Y'],
                'Missing continuous position update or vertical motion changed')
    return dict(before=a,after=b)

def electric_metrics(directory):
    scene=read(directory/'scene.csv')
    require(len(scene)>=1499 and all(r['stage']=='1a' for r in scene),'Incomplete laser fight')
    reactions=[sum(r[key]=='ce' for r in scene) for key in ('p1state','p2state')]
    require(sum(reactions)>100,'No electrical reaction coverage')
    first=int(scene[0]['frame'])
    events=[r for r in read(directory/'satellite-audio.csv') if int(r['frame'])>=first]
    sends=[r['value'] for r in events if r['event']=='send']
    dispatch=Counter(r['value'] for r in events if r['event']=='dispatch')
    require(sends and dispatch['a3'] and dispatch['aa'] and dispatch['c0'],'Missing laser audio coverage')
    prefix=False;invalid=0
    for cmd in sends:
        if prefix:
            invalid+=cmd not in ('a3','aa','c0')
            prefix=False
        elif cmd=='04':prefix=True
        elif cmd in ('a3','aa','c0'):invalid+=1
    return dict(frames=len(scene),reactions=reactions,send=dict(Counter(sends)),dispatch=dict(dispatch),
                invalid_prefixes=invalid,unfinished_prefix=prefix)

def electric_pair(before,after):
    a=electric_metrics(before);b=electric_metrics(after)
    require(a['dispatch'].get('04',0)>0,'No positive misdispatch reproduction')
    require(b['invalid_prefixes']==0 and not b['unfinished_prefix'] and not b['dispatch'].get('04',0),
            'Wrong prefix or dispatch remains')
    require(a['reactions']==b['reactions'],'Electrical reaction changed')
    for cmd in ('a3','aa'):
        require(a['dispatch'][cmd]==b['dispatch'][cmd], 'Laser cue lost')
    require(b['send']['c0']==b['dispatch']['c0'],'Lost buzz command')
    return dict(before=a,after=b)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case',choices=('quote','mesh','electric'))
    parser.add_argument('before',type=Path)
    parser.add_argument('after',type=Path)
    parser.add_argument('--pattern',default='*.png')
    args=parser.parse_args()
    try:
        if args.case=='quote':result=quote_delta(args.before,args.after,args.pattern)
        elif args.case=='mesh':result=mesh_pair(args.before,args.after)
        else:result=electric_pair(args.before,args.after)
    except (ValueError,OSError) as exc:
        parser.exit(1,f'FAIL {args.case}: {exc}\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()

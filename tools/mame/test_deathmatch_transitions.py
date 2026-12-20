#!/usr/bin/env python3
"""Directed 8x8 Death Match transition matrix on AES, both speeds, two ROMs.

Uses a six-walk Euler decomposition; each walk contains <=12 native fights.
Each entry is observed for 180 active frames before an accelerated KO. The
existing B2_STAGE latch directs only the next arena. See Lua for diagnostics.
No ROMs are included in output evidence. This does not certify cartridge timing.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import random
import re
import subprocess
import time

HERE = Path(__file__).resolve().parent
STAGES = tuple(range(0x15, 0x1d))
SPEEDS = ('standard', 'turbo')
BANKS = dict(zip(STAGES, (2, 3, 4, 4, 5, 6, 5, 2)))


def walks():
    rng = random.Random(1720)
    adj = {v: list(STAGES) for v in STAGES}
    for a in adj.values():
        rng.shuffle(a)
    stack, circuit = [0x17], []
    while stack:
        v = stack[-1]
        if adj[v]:
            stack.append(adj[v].pop())
        else:
            circuit.append(stack.pop())
    circuit.reverse()
    assert len(circuit) == 65 and len(set(zip(circuit, circuit[1:]))) == 64
    return [circuit[i:i+12] for i in range(0, 64, 11)]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def parse(log, route, speed, require_bank=True):
    lines = log.read_text(errors='replace').splitlines()
    rows = []
    result = []
    banks = []
    faults = []
    for line in lines:
        if line.startswith('DM_TRANSITION event=qualified '):
            entries = dict(re.findall(r'(\w+)=(\w+)', line))
            try:
                rows.append({k: int(v, 16 if k in ('from', 'to', 'speed') else 10)
                             for k, v in entries.items() if k != 'event'})
            except ValueError:
                faults.append('malformed qualified marker')
        elif line.startswith('DM_TRANSITION event=bank '):
            banks.append(line)
        elif line.startswith('DM_TRANSITION_RESULT '):
            result.append(line)
        elif 'event=exception ' in line or 'LUA ERROR' in line or 'HARDWARE_OBSERVER_ERROR' in line:
            faults.append(line)
    valid = []
    fields = {'frame','index','from','to','bank','speed','active','acks','samples','measured','writes','maxpx','badframes','outside','bada6','resumes','badresume','maxcycles'}
    for i, row in enumerate(rows):
        if (set(row) != fields or i >= len(route) or row['index'] != i+1
                or row['to'] != route[i] or row['from'] != (route[i-1] if i else 0)
                or row['bank'] != BANKS[route[i]] or row['speed'] != (0xa5 if speed=='turbo' else 0)
                or row['active'] != 180 or row['measured'] < 170 or row['acks'] < 180
                or row['samples'] < row['measured'] or row['writes'] < 180 or row['resumes'] == 0):
            faults.append(f'invalid coverage row {i+1}')
            break
        if i and require_bank:
            matches = [dict(re.findall(r'(\w+)=(\w+)', l)) for l in banks]
            matches = [e for e in matches if e.get('edge')==str(i) and e.get('pc')=='04d5fa']
            if len(matches)!=1:
                faults.append(f'missing/duplicate native bank write {i}'); break
            e=matches[0]
            if (int(e['from'],16)!=route[i-1] or int(e['to'],16)!=route[i]
                    or int(e['stage'],16)!=route[i] or int(e['oldbank'])!=BANKS[route[i-1]]
                    or int(e['newbank'])!=BANKS[route[i]] or e['mask']!='ffff'
                    or int(e['sr'],16)&0x0700!=0x0700):
                faults.append(f'bad bank write {i}');break
            row['classifier']=int(e['classifier'],16)
        elif i:
            row['classifier']=None # MVS slot mapping can invalidate early bus tap.
        valid.append(row)
    expected = f'DM_TRANSITION_RESULT PASS reason=none fights={len(route)} wins={len(route)-1} edges={len(route)-1} exceptions=0 reset=0 '
    complete = len(result)==1 and result[0].startswith(expected) and len(valid)==len(route) and not faults
    # Complete native observer verdict is required for qualification; partial
    # markers remain available as diagnostic data but aren't counted as PASS.
    return {'pass':complete,'rows':valid,'result':result,'faults':faults,'bank_events':banks,'log_sha256':sha(log)}


def summarize(cases):
    output={}
    for version in sorted({c['version'] for c in cases}):
        output[version]={}
        for speed in SPEEDS:
            seen={}; diagnostics=[]
            for c in cases:
                if c['version']!=version or c['speed']!=speed or not c['pass']: continue
                for r in c['rows'][1:]:
                    edge=f"{r['from']:02x}->{r['to']:02x}"
                    seen[edge]=r
                    if r['badframes'] or r['outside'] or r['bada6'] or r['badresume']:
                        diagnostics.append({'edge':edge,**r})
            missing=sorted({f'{a:02x}->{b:02x}' for a in STAGES for b in STAGES}-seen.keys())
            output[version][speed]={'qualified':len(seen),'missing':missing,'raster_alerts':diagnostics,'edges':seen,'unsafe_classifier_edges':[e for e,r in seen.items() if r['from'] in (0x17,0x18) and r['classifier'] is not None and r['classifier']!=0x2f9e3e]}
    return output


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mame',type=Path,required=True)
    p.add_argument('--bios-dir',type=Path,required=True)
    p.add_argument('--before',type=Path,help='directory containing neogeo.xml and whpdm.zip')
    p.add_argument('--after',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--system',choices=('aes','neogeo'),default='aes')
    p.add_argument('--critical-only',action='store_true',help='two directed critical bank-4 walks; not the full matrix')
    a=p.parse_args();a.out=a.out.resolve();a.out.mkdir(parents=True,exist_ok=True)
    inputs={'after':a.after.resolve()}
    if a.before: inputs['before']=a.before.resolve()
    for root in inputs.values():
        for name in ('neogeo.xml','whpdm.zip'): assert (root/name).is_file()
    paths = [[0x17,0x18,0x16,0x17,0x1b,0x18,0x1c,0x18,0x1a,0x17,0x15,0x19],
             [0x18,0x19,0x17,0x1c,0x17,0x1a,0x18,0x15,0x18,0x1b,0x17,0x16]] if a.critical_only else walks()
    jobs=[(v,s,i,w) for v in inputs for i,w in enumerate(paths) for s in SPEEDS]
    def run(job):
        v,s,i,w=job; root=inputs[v]; output=a.out/f'{v}-{s}-{i:02}';output.mkdir(exist_ok=True)
        (output/'cfg').mkdir(exist_ok=True)
        env=dict(os.environ,WHPR_HW_EXCEPTIONS='1',WHPR_HW_ARM_FRAME='500',WHPR_DECOR_SPEED=s,WHPR_TRANSITION_ROUTE=','.join(f'{x:02x}' for x in w),DRIVE_SCRIPT=str(HERE/'deathmatch_transition_matrix.lua'))
        cart=['-cart','whpdm'] if a.system=='aes' else ['whpdm']
        bios='unibios40' if a.system=='aes' else 'euro'
        cmd=[str(a.mame.resolve()),a.system,'-bios',bios,*cart,'-hashpath',str(root),'-rompath',f'{root};{a.bios_dir.resolve()}','-noreadconfig','-noautosave','-cfg_directory',str(output/'cfg'),'-nvram_directory',str(output/'nvram'),'-skip_gameinfo','-video','none','-sound','none','-nothrottle','-debug','-debugger','none','-seconds_to_run','700','-autoboot_script',str(HERE/'drive.lua')]
        started=time.monotonic();log=output/'mame.log'
        with log.open('w') as stream: r=subprocess.run(cmd,cwd=output,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=900)
        case=parse(log,w,s,require_bank=(a.system=='aes'));case.update(version=v,speed=s,walk=i,route=w,returncode=r.returncode,wall_seconds=round(time.monotonic()-started,2))
        if r.returncode:case['pass']=False
        (output/'case.json').write_text(json.dumps(case,indent=2)+'\n')
        return case
    cases=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
        for f in concurrent.futures.as_completed([pool.submit(run,j) for j in jobs]):
            c=f.result();cases.append(c);print(c['version'],c['speed'],c['walk'],c['pass'],flush=True)
    result={'scope':f'{a.system}, directed arena routes in Death Match; 180 active frames, accelerated KO', 'critical_only':a.critical_only, 'pins':{v:{x:sha(root/x) for x in ('neogeo.xml','whpdm.zip')} for v,root in inputs.items()},'scripts':{x:sha(HERE/x) for x in ('deathmatch_transition_matrix.lua','drive.lua','hardware_exceptions.lua')},'cases':cases,'summary':summarize(cases)}
    (a.out/'matrix-results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    return 0 if all(c['pass'] for c in cases) else 1

if __name__=='__main__': raise SystemExit(main())

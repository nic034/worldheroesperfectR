#!/usr/bin/env python3
"""Directed 8x8 Death Match transition matrix on AES or MVS, both speeds.

Uses a six-walk Euler decomposition plus two historical critical walks;
each walk contains <=12 native fights.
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


def critical_walks():
    """Repeat the historical ordered contexts, not just individual edges."""
    return [[0x17,0x18,0x16,0x17,0x1b,0x18,0x1c,0x18,0x1a,0x17,0x15,0x19],
            [0x18,0x19,0x17,0x1c,0x17,0x1a,0x18,0x15,0x18,0x1b,0x17,0x16]]


def full_walks():
    return walks() + critical_walks()


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


# 8 px is the existing release floor tolerance. A transition PASS is not
# equivalent to a graphics PASS, and the historical MVS offsets are not waived.
FLOOR_LIMIT = 8
ROW_FIELDS = {'frame','index','from','to','bank','speed','active','acks','samples',
              'measured','writes','maxpx','badframes','outside','bada6','resumes',
              'badresume','maxcycles'}
BANK_FIELDS = {'frame','edge','from','to','oldbank','newbank','stage','mask',
               'sr','pc','classifier'}


def marker_fields(line, prefix, fields, hex_fields):
    if not line.startswith(prefix):
        raise ValueError('wrong marker prefix')
    result = {}
    for token in line[len(prefix):].split():
        key, sep, value = token.partition('=')
        if not sep or key not in fields or key in result:
            raise ValueError('invalid or duplicate field: ' + token)
        base = 16 if key in hex_fields else 10
        pattern = r'[0-9a-fA-F]+' if base == 16 else r'[0-9]+'
        if not re.fullmatch(pattern, value):
            raise ValueError('invalid numeric field: ' + token)
        result[key] = int(value, base)
    if set(result) != fields:
        raise ValueError('missing marker fields')
    return result


def raster_faults(row):
    problems = []
    if row['maxpx'] > FLOOR_LIMIT or row['badframes']:
        problems.append('floor_offset')
    for field in ('outside', 'bada6', 'badresume'):
        if row[field]:
            problems.append(field)
    return problems


def parse(log, route, speed, require_bank=True):
    lines = log.read_text(errors='replace').splitlines()
    rows, result, banks, bank_rows, faults, diagnostic_events = [], [], [], [], [], []
    for line in lines:
        if line.startswith('DM_TRANSITION event=qualified '):
            try:
                rows.append(marker_fields(line, 'DM_TRANSITION event=qualified ',
                                          ROW_FIELDS, {'from','to','speed'}))
            except ValueError as exc:
                faults.append('malformed qualified marker: ' + str(exc))
        elif line.startswith('DM_TRANSITION event=bank '):
            banks.append(line)
            try:
                bank_rows.append(marker_fields(line, 'DM_TRANSITION event=bank ',
                    BANK_FIELDS, {'from','to','stage','mask','sr','pc','classifier'}))
            except ValueError as exc:
                faults.append('malformed bank marker: ' + str(exc))
        elif line.startswith('DM_TRANSITION event=floor_alert ') or line.startswith('DM_TRANSITION event=latency_peak '):
            diagnostic_events.append(line)
        elif line.startswith('DM_TRANSITION_RESULT '):
            result.append(line)
        elif 'event=exception ' in line or 'LUA ERROR' in line.upper() or 'HARDWARE_OBSERVER_ERROR' in line:
            faults.append(line)
    valid = []
    for i, row in enumerate(rows):
        if (i >= len(route) or row['index'] != i+1
                or row['to'] != route[i] or row['from'] != (route[i-1] if i else 0)
                or row['bank'] != BANKS[route[i]] or row['speed'] != (0xa5 if speed=='turbo' else 0)
                or row['frame'] == 0 or (valid and row['frame'] <= valid[-1]['frame'])
                or row['active'] != 180 or not 170 <= row['measured'] <= row['active']
                or row['acks'] < 180 or row['samples'] < row['measured']
                or not 180 <= row['writes'] <= row['acks'] or row['resumes'] == 0
                or row['badframes'] > row['measured'] or row['badresume'] > row['resumes']
                or row['bada6'] > row['acks'] or row['outside'] > row['writes']
                or row['maxpx'] > 256 or row['maxcycles'] == 0
                or bool(row['badframes']) != (row['maxpx'] > FLOOR_LIMIT)):
            faults.append(f'invalid coverage row {i+1}')
            break
        row['classifier'] = None
        if i and require_bank:
            matches = [e for e in bank_rows if e['edge']==i and e['pc']==0x04d5fa]
            if len(matches)!=1:
                faults.append(f'missing/duplicate native bank write {i}'); break
            e=matches[0]
            if (e['from']!=route[i-1] or e['to']!=route[i] or e['stage']!=route[i]
                    or e['oldbank']!=BANKS[route[i-1]] or e['newbank']!=BANKS[route[i]]
                    or e['mask']!=0xffff or e['sr']&0x0700!=0x0700
                    or not valid[-1]['frame'] < e['frame'] <= row['frame']):
                faults.append(f'bad bank write {i}');break
            row['classifier']=e['classifier']
            if row['from'] in (0x17,0x18) and row['classifier']!=0x2f9e3e:
                faults.append(f'unsafe bank-4 classifier at edge {i}');break
        valid.append(row)
    expected = (f'DM_TRANSITION_RESULT PASS reason=none fights={len(route)} wins={len(route)-1} '
                f'edges={len(route)-1} exceptions=0 reset=0 bank_writes={len(banks)}')
    complete = result==[expected] and len(valid)==len(route) and not faults
    if result != [expected]:
        faults.append('missing, duplicate or non-passing native terminal marker')
    alerts = [{**r, 'problems': raster_faults(r)} for r in valid if raster_faults(r)]
    # The historic PASS means only that the next fight was reached. It does
    # not attest to the floor, resume address, or native bank instrumentation.
    return {'pass':complete, 'transition_pass':complete,
            'raster_pass':complete and not alerts, 'bank_verified':complete and require_bank,
            'rows':valid, 'result':result, 'faults':faults, 'raster_alerts':alerts,
            'bank_events':banks, 'diagnostic_events':diagnostic_events, 'log_sha256':sha(log)}


def summarize(cases):
    output={}
    for version in sorted({c['version'] for c in cases}):
        output[version]={}
        for speed in SPEEDS:
            seen={}; diagnostics=[]; repeats=[]; unsafe=[]
            for c in cases:
                if c['version']!=version or c['speed']!=speed or not c['pass']: continue
                for i, r in enumerate(c['rows']):
                    edge=f"{r['from']:02x}->{r['to']:02x}"
                    if raster_faults(r):
                        diagnostics.append({'edge':edge,'walk':c['walk'],**r,'problems':raster_faults(r)})
                    if not i:
                        continue # First fight is not an arena-to-arena edge.
                    if r['classifier'] is None or (r['from'] in (0x17,0x18) and r['classifier']!=0x2f9e3e):
                        unsafe.append(edge)
                    if edge in seen:
                        repeats.append(edge)
                        # Keep the worst measured row; do not let a later clean
                        # duplicate hide a failure in the first occurrence.
                        if (r['maxpx'],r['badframes']) <= (seen[edge]['maxpx'],seen[edge]['badframes']):
                            continue
                    seen[edge]=r
            missing=sorted({f'{a:02x}->{b:02x}' for a in STAGES for b in STAGES}-seen.keys())
            output[version][speed]={'qualified':len(seen),'missing':missing,'raster_alerts':diagnostics,
                                    'edges':seen,'duplicate_edges':sorted(set(repeats)),
                                    'unsafe_classifier_edges':sorted(set(unsafe))}
    return output


def release_gate(cases, summary, paths, versions):
    """Strictly qualify planned transitions separately from visual results."""
    expected = {f'{a:02x}->{b:02x}' for w in paths for a,b in zip(w,w[1:])}
    failures=[]
    for version in versions:
        for speed in SPEEDS:
            selected=[c for c in cases if c['version']==version and c['speed']==speed]
            if sorted(c['walk'] for c in selected)!=list(range(len(paths))):
                failures.append(f'{version}/{speed}: incomplete or duplicate walks')
            if any(not 0 <= c['walk'] < len(paths) or c['route']!=paths[c['walk']] for c in selected):
                failures.append(f'{version}/{speed}: unexpected walk route')
            if any(not c['pass'] or not c.get('bank_verified') for c in selected):
                failures.append(f'{version}/{speed}: transition or bank observation failed')
            result=summary.get(version,{}).get(speed,{})
            if set(result.get('edges',{}))!=expected:
                failures.append(f'{version}/{speed}: wrong or incomplete edge coverage')
            if result.get('unsafe_classifier_edges'):
                failures.append(f'{version}/{speed}: unverified/unsafe native bank write')
            if version=='after' and result.get('raster_alerts'):
                failures.append(f'{version}/{speed}: raster alerts remain')
    # When a baseline is provided, compare matched walk/entry peaks. Peaks are
    # a conservative gate, not proof of equal interrupt-path cycle latency.
    if 'before' in versions:
        prior={(c['speed'],c['walk']):c for c in cases if c['version']=='before' and c['pass']}
        for c in cases:
            if c['version']!='after' or not c['pass']:
                continue
            b=prior.get((c['speed'],c['walk']))
            if not b or len(b['rows'])!=len(c['rows']) or b['route']!=c['route']:
                failures.append(f"after/{c['speed']}/{c['walk']}: missing matched baseline")
                continue
            for r, old in zip(c['rows'],b['rows']):
                if ((r['from'],r['to'])!=(old['from'],old['to']) or
                        any(r[k]>old[k] for k in ('maxpx','badframes','outside','bada6','badresume','maxcycles'))):
                    failures.append(f"after/{c['speed']}/{c['walk']}/entry{r['index']}: raster metric regression")
    return {'pass':not failures,'failures':failures,'expected_edges_per_speed':len(expected),
            'floor_limit_px':FLOOR_LIMIT,'matched_baseline': 'before' in versions}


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
    a=p.parse_args();a.out=a.out.resolve()
    if a.workers < 1: p.error('--workers must be positive')
    if a.out.exists() and any(a.out.iterdir()): p.error('--out must be a fresh directory')
    a.out.mkdir(parents=True,exist_ok=True)
    script='deathmatch_transition_matrix.lua' if a.system=='aes' else 'deathmatch_transition_mvs_bank.lua'
    inputs={'after':a.after.resolve()}
    if a.before: inputs['before']=a.before.resolve()
    for root in inputs.values():
        for name in ('neogeo.xml','whpdm.zip'): assert (root/name).is_file()
    paths = critical_walks() if a.critical_only else full_walks()
    jobs=[(v,s,i,w) for v in inputs for i,w in enumerate(paths) for s in SPEEDS]
    def run(job):
        v,s,i,w=job; root=inputs[v]; output=a.out/f'{v}-{s}-{i:02}';output.mkdir(exist_ok=True)
        (output/'cfg').mkdir(exist_ok=True)
        env=dict(os.environ,WHPR_HW_EXCEPTIONS='1',WHPR_HW_ARM_FRAME='500',WHPR_DECOR_SPEED=s,WHPR_TRANSITION_ROUTE=','.join(f'{x:02x}' for x in w),DRIVE_SCRIPT=str(HERE/script))
        cart=['-cart','whpdm'] if a.system=='aes' else ['whpdm']
        bios='unibios40' if a.system=='aes' else 'euro'
        cmd=[str(a.mame.resolve()),a.system,'-bios',bios,*cart,'-hashpath',str(root),'-rompath',f'{root};{a.bios_dir.resolve()}','-noreadconfig','-noautosave','-cfg_directory',str(output/'cfg'),'-nvram_directory',str(output/'nvram'),'-skip_gameinfo','-video','none','-sound','none','-nothrottle','-debug','-debugger','none','-seconds_to_run','700','-autoboot_script',str(HERE/'drive.lua')]
        started=time.monotonic();log=output/'mame.log'
        error=None
        with log.open('w') as stream:
            try:
                r=subprocess.run(cmd,cwd=output,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=900)
                rc=r.returncode
            except (subprocess.TimeoutExpired,OSError) as exc:
                rc=None; error=str(exc)
        case=parse(log,w,s,require_bank=True);case.update(version=v,speed=s,walk=i,route=w,returncode=rc,wall_seconds=round(time.monotonic()-started,2))
        if rc!=0:
            case['pass']=case['transition_pass']=case['raster_pass']=case['bank_verified']=False
            case['faults'].append(error or f'MAME exited with {rc}')
        (output/'case.json').write_text(json.dumps(case,indent=2)+'\n')
        return case
    cases=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
        for f in concurrent.futures.as_completed([pool.submit(run,j) for j in jobs]):
            c=f.result();cases.append(c);print(c['version'],c['speed'],c['walk'],c['pass'],flush=True)
    cases.sort(key=lambda c:(c['version'],c['speed'],c['walk']))
    summary=summarize(cases)
    gate=release_gate(cases,summary,paths,inputs)
    result={'scope':f'{a.system}, directed arena routes in Death Match; 180 active frames, accelerated KO', 'critical_only':a.critical_only, 'pins':{v:{x:sha(root/x) for x in ('neogeo.xml','whpdm.zip')} for v,root in inputs.items()},'scripts':{x:sha(HERE/x) for x in (script,'drive.lua','hardware_exceptions.lua',Path(__file__).name)},'cases':cases,'summary':summary,'release_gate':gate}
    (a.out/'matrix-results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print('Critical subset gate:' if a.critical_only else 'Full matrix release gate:',
          'PASS' if gate['pass'] else 'FAIL', flush=True)
    for issue in gate['failures']: print(issue,flush=True)
    return 0 if gate['pass'] else 1

if __name__=='__main__': raise SystemExit(main())

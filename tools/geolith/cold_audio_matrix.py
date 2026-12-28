#!/usr/bin/env python3
"""Run the Geolith cold/reset gate using local user-owned ROM/BIOS files.

Only numerical aggregate and hashes enter evidence.json. Log and save
directories remain local; no recordings, ROM data or save bytes are exported.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import itertools
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile

BIOS = {
    ('aes', 'us'): ('aes.zip', 'neo-epo.bin', 2),
    ('aes', 'eu'): ('aes.zip', 'neo-epo.bin', 2),
    ('aes', 'jp'): ('aes.zip', 'neo-po.bin', 0),
    ('mvs', 'us'): ('neogeo.zip', 'sp-u2.sp1', 1),
    ('mvs', 'eu'): ('neogeo.zip', 'sp-s2.sp1', 2),
    ('mvs', 'jp'): ('neogeo.zip', 'japan-j3.bin', 0),
}

def sha(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def fields(line):
    return {k: int(v) if v.isdigit() else v
            for k, v in (part.split('=', 1) for part in line.split()[1:] if '=' in part)}

def validate(log, core_log, case, returncode):
    windows = [fields(line) for line in log.splitlines() if line.startswith('WINDOW ')]
    fights = [fields(line) for line in log.splitlines() if line.startswith('COMBAT ')]
    cycles = [fields(line) for line in log.splitlines() if line.startswith('CYCLE ')]
    results = [fields(line) for line in log.splitlines() if line.startswith('RESULT ')]
    core = [fields(line) for line in log.splitlines() if line.startswith('CORE ')]
    expected_file = BIOS[case['system'], case['region']][1]
    expected_country = BIOS[case['system'], case['region']][2]
    selected_bios = re.findall(r'^Loading (\S+?\.(?:bin|sp1))\s*$', core_log, re.MULTILINE)
    loaded = re.findall(r'^Loaded: .*?([^/\\]+\.(?:nv|mcr))\s*$', core_log, re.MULTILINE)
    errors = []
    if returncode != 0:
        errors.append(f'process_exit={returncode}')
    if not core or core[0].get('observer') != int(case['observer']):
        errors.append('wrong_core_observer')
    if expected_file not in selected_bios:
        errors.append('BIOS_not_observed')
    if case['seed'] and not any(x.endswith('.mcr') for x in loaded):
        errors.append('seed_card_not_loaded')
    if case['seed'] and case['system']=='mvs' and case.get('seed_nv') and not any(x.endswith('.nv') for x in loaded):
        errors.append('seed_nv_not_loaded')
    if len(results)!=1 or results[0].get('status')!='PASS':
        errors.append('result_not_pass')
    if len(fights)!=2 or {f['cycle'] for f in fights}!={0,1}:
        errors.append('missing_cold_or_reset_combat')
    if len(cycles)!=2 or any(c['status']!='PASS' or c['windows']!=3 for c in cycles):
        errors.append('cycles_not_pass')
    for f in fights:
        if (f['country']!=expected_country or f['mvs']!=(128 if case['system']=='mvs' else 0)
                or f['mode']!=int(case['mode']=='dm') or f['speed']!=(165 if case['speed']=='turbo' else 0)):
            errors.append('wrong_country_system_mode_speed')
    combat = [w for w in windows if w['phase']=='combat']
    if len(combat)!=6 or {(w['cycle'],w['index']) for w in combat}!={(c,i) for c in range(2) for i in range(3)}:
        errors.append('missing_combat_windows')
    for w in combat:
        expected = 'SINK_MUTED' if case['mute'] and w['index']==1 else 'SIGNAL'
        if w['class']!=expected or w['expect']!=expected or w['samples']<100_000:
            errors.append(f"audio_window_{w['cycle']}_{w['index']}")
        if (w['raw_l']*100<w['samples'] or w['raw_r']*100<w['samples']
                or min(w['peak_l'],w['peak_r'])<32 or min(w['energy_l'],w['energy_r'])<64*w['samples']):
            errors.append('raw_stereo_below_threshold')
        if expected=='SINK_MUTED' and (w['sink_l'] or w['sink_r']):
            errors.append('mute_not_silent')
        if expected=='SIGNAL' and (w['sink_l']!=w['raw_l'] or w['sink_r']!=w['raw_r']):
            errors.append('unmuted_sink_mismatch')
        if case['observer'] and (w['nmi_samples']!=120 or w['nmi_on']==0 or w['commands']==0):
            errors.append('sound_command_or_nmi_missing')
    return {'status': 'PASS' if not errors else 'FAIL', 'errors': errors,
            'core':core[0] if core else None,'bios_observed':selected_bios,
            'seed_loaded':[Path(x).suffix for x in loaded],
            'combat':fights,'windows':windows,'cycles':cycles}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bench',required=True,type=Path,help='instrumented cold_audio_bench executable')
    p.add_argument('--plain-bench',type=Path,help='same harness linked to pristine upstream core')
    p.add_argument('--rom',required=True,type=Path)
    p.add_argument('--bios',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path,help='new output directory')
    p.add_argument('--aes-card',type=Path,help='local 2048-byte previously saved AES card')
    p.add_argument('--mvs-card',type=Path,help='local 2048-byte previously used MVS card')
    p.add_argument('--mvs-nv',type=Path,help='local 65536-byte MVS backup RAM')
    p.add_argument('--baseline',type=Path,help='optional predecessor NEO diagnostic control (not release gate)')
    p.add_argument('--deathmatch',action='store_true',help='include western DM normal/Turbo in observer matrix')
    p.add_argument('--jobs',type=int,default=3)
    args=p.parse_args()
    for path in (args.rom,args.bios,args.bench,args.plain_bench,args.aes_card,args.mvs_card,args.mvs_nv,args.baseline):
        if path is not None and not path.exists(): p.error(f'missing input: {path}')
    for path,size in ((args.aes_card,2048),(args.mvs_card,2048),(args.mvs_nv,65536)):
        if path and path.stat().st_size!=size:p.error(f'wrong seed size: {path}')
    if args.mvs_nv and not args.mvs_card:p.error('--mvs-nv requires --mvs-card')
    if args.jobs<1:p.error('--jobs must be positive')
    args.out.mkdir(parents=True,exist_ok=False)
    meta={}
    for (sysname,region),(archive,member,country) in BIOS.items():
        with zipfile.ZipFile(args.bios/archive) as z:
            meta[f'{sysname}-{region}']={'archive':archive,'member':member,
                'sha256':hashlib.sha256(z.read(member)).hexdigest(),'country':country}
    cases=[]
    def add(group,sysname,region,card='on',wp='off',speed='normal',mode='normal',seed=None,observer=True):
        cases.append({'id':f'{group}-{sysname}-{region}-{card}-{wp}-{mode}-{speed}',
                      'group':group,'system':sysname,'region':region,'card':card,'wp':wp,
                      'speed':speed,'mode':mode,'seed':seed,'seed_nv':bool(seed and sysname=='mvs' and args.mvs_nv),
                      'observer':observer,'mute':True})
    for s,r,c in itertools.product(('aes','mvs'),('us','eu','jp'),('on','off')):add('fresh',s,r,c)
    for s,r in itertools.product(('aes','mvs'),('us','eu')):
        add('protected',s,r,wp='on')
        add('turbo',s,r,speed='turbo')
        if args.plain_bench:add('pristine',s,r,observer=False)
        if (s=='aes' and args.aes_card) or (s=='mvs' and args.mvs_card):add('persisted',s,r,seed=True)
        if args.deathmatch:
            for speed in ('normal','turbo'):add('deathmatch',s,r,mode='dm',speed=speed)
    if args.baseline:
        for r in ('us','eu'):add('predecessor','mvs',r)
    cases.sort(key=lambda c:(c['region'] not in ('us','eu'),c['group'],c['id']))
    def run(case):
        rom=(args.baseline if case['group']=='predecessor' else args.rom).resolve()
        directory=(args.out/case['id']).resolve()
        directory.mkdir()
        if case['seed']:
            src=args.aes_card if case['system']=='aes' else args.mvs_card
            shutil.copyfile(src,directory/(rom.stem+'.mcr'))
            if case['seed_nv']:shutil.copyfile(args.mvs_nv,directory/(rom.stem+'.nv'))
        exe=(args.bench if case['observer'] else args.plain_bench).resolve()
        cmd=[str(exe),str(rom),str(args.bios.resolve()),str(directory),case['system'],case['region'],
             case['card'],case['wp'],case['mode'],case['speed'],'mute' if case['mute'] else 'plain']
        try:
            completed=subprocess.run(cmd,capture_output=True,text=True,timeout=240)
            log,core_log,rc=completed.stdout,completed.stderr,completed.returncode
        except subprocess.TimeoutExpired as e:
            log=(e.stdout or b'').decode(errors='replace');core_log=(e.stderr or b'').decode(errors='replace');rc=124
        (directory/'report.log').write_text(log)
        (directory/'core.log').write_text(core_log)
        result=validate(log,core_log,case,rc)
        return {**case,**result}
    for executable in [args.bench,args.plain_bench]:
        if executable:subprocess.run([str(executable.resolve()),'--selftest'],check=True)
    evidence={'schema':1,'rom_sha256':sha(args.rom),'baseline_sha256':sha(args.baseline) if args.baseline else None,
              'bios':meta,'bench_sha256':sha(args.bench),'plain_bench_sha256':sha(args.plain_bench) if args.plain_bench else None,
              'seed_sha256':{k:sha(v) for k,v in [('aes_card',args.aes_card),('mvs_card',args.mvs_card),('mvs_nv',args.mvs_nv)] if v},
              'criteria':'120 frames x 3 per cold/reset combat; stereo raw threshold; muted middle window; upstream signal must persist',
              'cases':[]}
    with ThreadPoolExecutor(max_workers=args.jobs) as executor:
        futures=[executor.submit(run,c) for c in cases]
        for future in as_completed(futures):
            result=future.result();evidence['cases'].append(result)
            print(f"{result['id']}: {result['status']} {', '.join(result['errors'])}",flush=True)
            evidence['cases'].sort(key=lambda c:c['id'])
            (args.out/'evidence.json').write_text(json.dumps(evidence,indent=2)+'\n')
    release=[c for c in evidence['cases'] if c['group']!='predecessor']
    evidence['pass']=sum(c['status']=='PASS' for c in release);evidence['total']=len(release)
    evidence['status']='PASS' if evidence['pass']==evidence['total'] else 'FAIL'
    (args.out/'evidence.json').write_text(json.dumps(evidence,indent=2)+'\n')
    print(f"RELEASE {evidence['pass']}/{evidence['total']} {evidence['status']}",flush=True)
    return int(evidence['status']!='PASS')

if __name__=='__main__':sys.exit(main())

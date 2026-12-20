#!/usr/bin/env python3
"""Run the 76 accelerated saw-trap WIN result paths on AES/MVS.

Each case waits for an actual stage-16 saw attack before setting the opponent
to five life and two falls. The native hit must then cause the third fall,
count and result. This is not a natural-life or all-stage claim.
"""

import argparse
import concurrent.futures
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from zipfile import ZipFile

import test_timeout_win as base


SCRIPTS = Path(__file__).resolve().parent
PROFILES, FIGHTERS, SIDES = base.PROFILES, base.FIGHTERS, base.SIDES
FULL_TRAP_WIN = len(PROFILES)*len(FIGHTERS)*len(SIDES)
SELECT = re.compile(r'MATRIX_TRAP_SELECT frame=(\d+) slot=(\d+) fighter=(\d+)')
FIGHT = re.compile(r'MATRIX_TRAP_FIGHT frame=(\d+) c1=(\d+) c2=(\d+) stage=([0-9a-f]{2}) bank=(\d+)')
FIXTURE = re.compile(r'MATRIX_TRAP_FIXTURE frame=(\d+) victim=(\d+) attack=([0-9a-f]{4}) pc=([0-9a-f]{6}) before=([0-9a-f]{2}) life=05 falls=2')
DAMAGE = re.compile(r'MATRIX_TRAP_DAMAGE frame=(\d+) attack=([0-9a-f]{4}) amount=(\d+) pc=([0-9a-f]{6})')
KO = re.compile(r'MATRIX_TRAP_KO frame=(\d+) pc=([0-9a-f]{6})')
FALL = re.compile(r'MATRIX_TRAP_FALL frame=(\d+) count=3')
NATIVE = re.compile(r'MATRIX_TRAP_NATIVE_RESULT frame=(\d+) loser=(\d+) result=3')
RESULT = re.compile(
    r'MATRIX_TRAP_RESULT fighter=(\d+) target=(\d+) side=(\d+) victim=(\d+) route=(win) stage=([0-9a-f]{2}) bank=(\d+) '
    r'armed=(true|false) damage=(true|false) ko=(true|false) fall=(true|false) '
    r'fe=(true|false) fd=(true|false) post=(true|false) loser=(\d+) '
    r'phase=(\d+) result=(\d+) reason=(\S+) status=(PASS|FAIL)')


def name(task):
    profile, fighter, side = task
    return f'{PROFILES[profile][0]}-f{fighter:02d}-p{side}-dm-trap-win16'


def one(lines, prefix, pattern):
    found = [line.strip() for line in lines if line.startswith(prefix)]
    if len(found) != 1:
        return None
    return pattern.fullmatch(found[0])


def validate(task, lines, returncode):
    profile, fighter, side = task
    target=1 if fighter==16 else 16
    victim=3-side
    errors=[]
    if returncode!=0: errors.append(f'MAME return code {returncode}')
    if any('[LUA ERROR]' in line or 'Fatal error:' in line for line in lines):
        errors.append('MAME or Lua error')
    if any(line.startswith('MATRIX_TRAP_ERROR ') for line in lines):
        errors.append('fixture-reported error')
    selections=[SELECT.fullmatch(line.strip()) for line in lines if line.startswith('MATRIX_TRAP_SELECT ')]
    ids=(fighter,target) if side==1 else (target,fighter)
    if len(selections)!=2 or not all(selections) or sorted((int(m[2]),int(m[3])) for m in selections)!=[
            (1,ids[0]),(2,ids[1])]:
        errors.append('selected player ID/side evidence missing or contradictory')
    fight=one(lines,'MATRIX_TRAP_FIGHT ',FIGHT)
    if not fight or (int(fight[2]),int(fight[3]),fight[4],int(fight[5]))!=(ids[0],ids[1],'16',3):
        errors.append('fight/arena/bank evidence missing or contradictory')
    fixture=one(lines,'MATRIX_TRAP_FIXTURE ',FIXTURE)
    damage=one(lines,'MATRIX_TRAP_DAMAGE ',DAMAGE)
    ko=one(lines,'MATRIX_TRAP_KO ',KO)
    fall=one(lines,'MATRIX_TRAP_FALL ',FALL)
    native=one(lines,'MATRIX_TRAP_NATIVE_RESULT ',NATIVE)
    result=one(lines,'MATRIX_TRAP_RESULT ',RESULT)
    if not all((fixture,damage,ko,fall,native,result)):
        errors.append('trap damage/KO/fall/count/result chain incomplete')
        return errors,None
    if (int(fixture[2])!=victim or (fixture[3],damage[2],int(damage[3]))!=('0993','0993',10) or
            not (0x2f8800<=int(fixture[4],16)<0x2fa000 and 0x2f8800<=int(damage[4],16)<0x2fa000)):
        errors.append('not the expected native saw trap damage')
    frames=[int(m[1]) for m in (fixture,damage,ko,fall,native)]
    if frames!=sorted(frames) or frames[-1]-frames[0]>1600:
        errors.append('trap result timing/order contradictory')
    if int(native[2])!=victim or (int(result[1]),int(result[2]),int(result[3]),int(result[4]),
            result[5],result[6],int(result[7]))!=(fighter,target,side,victim,'win','16',3):
        errors.append('wrong fighter, player side, stage or loser')
    if (any(result[i]!='true' for i in range(8,15)) or int(result[15])!=victim or
            int(result[16])!=2 or int(result[17])!=5 or result[18]!='complete' or
            result[19]!='PASS'):
        errors.append('native result or post checkpoint incomplete')
    observed=dict(fixture_frame=frames[0],damage_frame=frames[1],ko_frame=frames[2],
                  fall_frame=frames[3],result_frame=frames[4],attack=int(fixture[3],16),
                  loser=int(native[2]),post=result[14]=='true')
    return errors,observed


def run_one(task, *, output, mame, rom, bios, timeout):
    profile,fighter,side=task
    system,bios_name=PROFILES[profile]
    directory=output/name(task)
    directory.mkdir()
    env={key:value for key,value in os.environ.items() if not key.startswith('WHPR_')
         and key not in ('DRIVE_SCRIPT','OUT','GAME','S','T','D','DM')}
    env.update(DRIVE_SCRIPT=str(SCRIPTS/'trap_win.lua'),WHPR_MATRIX_FIGHTER=str(fighter),
               WHPR_MATRIX_SIDE=str(side),WHPR_MATRIX_STAGE='16')
    cmd=[mame,system,'-bios',bios_name,*(['-cart'] if system=='aes' else []),'whpdm',
         '-hashpath',str(rom),'-rompath',f'{rom};{bios}','-noreadconfig','-noautosave',
         '-skip_gameinfo','-video','none','-sound','none','-nothrottle','-seconds_to_run','180',
         '-autoboot_script',str(SCRIPTS/'drive.lua')]
    started=time.monotonic()
    log=directory/'mame.log'
    try:
        with log.open('wb') as stream:
            run=subprocess.run(cmd,cwd=directory,env=env,stdout=stream,stderr=subprocess.STDOUT,
                               timeout=timeout,check=False)
        returncode=run.returncode
        external_error=None
    except (OSError,subprocess.TimeoutExpired) as exc:
        returncode=None
        external_error=repr(exc)
    lines=log.read_text(encoding='utf-8',errors='replace').splitlines() if log.exists() else []
    errors,observed=validate(task,lines,returncode)
    if external_error: errors.append(external_error)
    case=dict(profile=profile,fighter=fighter,side=side,stage='16',status='PASS' if not errors else 'FAIL',
              errors=errors,observed=observed,mame_returncode=returncode,
              log_sha256=base.sha(log) if log.exists() else None,
              seconds=round(time.monotonic()-started,3),path=directory.name)
    base.atomic_json(directory/'case.json',case)
    return case


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rom',required=True,type=Path)
    parser.add_argument('--bios-dir',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--mame',default='mame')
    parser.add_argument('--profile',action='append',choices=PROFILES)
    parser.add_argument('--fighter',action='append',type=int,choices=FIGHTERS)
    parser.add_argument('--side',action='append',type=int,choices=SIDES)
    parser.add_argument('--jobs',type=int,default=2)
    parser.add_argument('--timeout',type=float,default=90)
    parser.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    if not 1<=args.jobs<=8 or not 0<args.timeout<=600:
        parser.error('jobs must be 1..8 and timeout 0..600 seconds')
    rom,bios,output=(p.expanduser().resolve() for p in (args.rom,args.bios_dir,args.output))
    mame=shutil.which(args.mame)
    if not mame: parser.error(f'MAME not found: {args.mame}')
    mame=str(Path(mame).resolve())
    for path in (rom/'whpdm.zip',rom/'neogeo.xml',bios/'aes.zip',bios/'neogeo.zip'):
        if not path.is_file(): parser.error(f'required input missing: {path}')
    with ZipFile(rom/'whpdm.zip') as chips:
        if len(chips.namelist())!=24:
            parser.error('expected 24-chip current compact release')
        program=tuple(hashlib.sha1(chips.read(n)).hexdigest() for n in ('whpr-p1.p1','whpr-p2.p2'))
        if program!=base.RELEASE_PROGRAM:
            parser.error('program SHA-1 does not match the pinned final Jack helper kit')
    tasks=list(itertools.product(args.profile or PROFILES,args.fighter or FIGHTERS,args.side or SIDES))
    if len(tasks)!=len(set(tasks)): parser.error('duplicate matrix cells requested')
    manifest=dict(schema=1,scope='accelerated opponent third-fall WIN from native saw trap on stage 0x16',
                  full_trap_win_cells=FULL_TRAP_WIN,selected_cells=len(tasks),tasks=[list(task) for task in tasks],
                  program_sha1=list(program),rom_zip_sha256=base.sha(rom/'whpdm.zip'),
                  xml_sha256=base.sha(rom/'neogeo.xml'),mame_sha256=base.sha(mame),
                  mame_version=subprocess.check_output([mame,'-version'],text=True,timeout=30).strip(),
                  bios_sha256={profile:base.sha(bios/(system+'.zip')) for profile,(system,_) in PROFILES.items()},
                  probe_sha256={name:base.sha(SCRIPTS/name) for name in
                                ('drive.lua','trap_win.lua','test_trap_win.py','test_timeout_win.py')})
    cases=[]
    if args.resume:
        if not (output/'manifest.json').is_file(): parser.error('resume requires existing manifest.json')
        if json.loads((output/'manifest.json').read_text(encoding='utf-8'))!=manifest:
            parser.error('resume inputs, probes or selected tasks differ from original run')
        for task in tasks:
            directory=output/name(task)
            case_file=directory/'case.json'
            if not case_file.is_file():
                if directory.exists():
                    backup=directory.with_name(directory.name+'.interrupted')
                    if backup.exists(): parser.error(f'interrupted backup already exists: {backup}')
                    directory.rename(backup)
                continue
            case=json.loads(case_file.read_text(encoding='utf-8'))
            log=directory/'mame.log'
            if (not log.is_file() or case.get('log_sha256')!=base.sha(log) or
                    tuple(case.get(k) for k in ('profile','fighter','side'))!=task):
                parser.error(f'resume evidence changed or malformed: {directory}')
            errors,observed=validate(task,log.read_text(errors='replace').splitlines(),case.get('mame_returncode'))
            if case.get('status')=='PASS' and (errors or observed!=case.get('observed')):
                parser.error(f'resume PASS disagrees with saved log: {directory}')
            cases.append(case)
    else:
        output.mkdir(parents=True,exist_ok=False)
        base.atomic_json(output/'manifest.json',manifest)
    completed={tuple(case[k] for k in ('profile','fighter','side')) for case in cases}
    remaining=[task for task in tasks if task not in completed]
    base.atomic_json(output/'summary.json',dict(manifest=manifest,completed=len(cases),
                     passed=sum(c['status']=='PASS' for c in cases),cases=cases))
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            futures={pool.submit(run_one,task,output=output,mame=mame,rom=rom,bios=bios,
                                 timeout=args.timeout):task for task in remaining}
            for future in concurrent.futures.as_completed(futures):
                task=futures[future]
                try: case=future.result()
                except Exception as exc:
                    case=dict(profile=task[0],fighter=task[1],side=task[2],stage='16',status='FAIL',
                              errors=[repr(exc)],path=name(task))
                cases.append(case)
                print(f'{name(task)}: {case["status"]}',flush=True)
                base.atomic_json(output/'summary.json',dict(manifest=manifest,completed=len(cases),
                    passed=sum(c['status']=='PASS' for c in cases),cases=cases))
    finally:
        base.atomic_json(output/'summary.json',dict(manifest=manifest,completed=len(cases),
            passed=sum(c['status']=='PASS' for c in cases),cases=cases))
    return int(len(cases)!=len(tasks) or any(c['status']!='PASS' for c in cases))


if __name__=='__main__':
    raise SystemExit(main())

#!/usr/bin/env python3
"""Run and qualify input-only full matches/campaigns with MAME 0.276.

No ROMs are included. A failed or incomplete bot attempt never becomes a PASS.
The observer reads native state but changes only controller inputs.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import subprocess
import time

from natural_video_gate import qualify_video, coverage

HERE=Path(__file__).resolve().parent
STAGE_BANKS={0x15:2,0x16:3,0x17:4,0x18:4,0x19:5,0x1a:6,0x1b:5,0x1c:2}
PROFILES={'aes':('aes','unibios40'),'mvs':('neogeo','euro')}
FIELDS={
 'start_rejected': {'life1','life2','timer','stage','bank','lock'},
 'round_start': {'round','match','fighter','opponent','stage','bank','life1','life2','timer','players','speed'},
 'round_end': {'round','match','loser','active','duration','timer_min','life1_min','life2_min','damaged'},
 'match_end': {'match','winner','rounds','opponent','stage','p1wins','p2wins'},
 'checkpoint': {'match','kind','state','bank','stage','result','players','life1','life2','timer','fighter','opponent','speed'},
 'continue_prompt': {'number','match'}, 'continue_resume': {'number'},
 'ending': {'bank'}, 'game_over': {'bank'}, 'title_transition': {'state'}, 'title': {'state'},
 'phase': {'state','bank','stage','result','players'}, 'cursor': {'selection'}, 'mode': {'selection'},
 'fault': {'code','pc','count'},
}
HEX={'stage','speed','timer','timer_min','pc'}
TOKENS={'kind','code'}
RESULT_FIELDS={'status','reason','goal','mode','speed','p1','p2','rounds','matches','continues',
               'ending_frames','game_over_frames','frame','exceptions','reset'}


def supported_mame_help(text):
    """MAME 0.276 prints `MAME v0.276 (unknown)`, not a bare number."""
    return re.search(r"(?m)^MAME\s+v?0\.276(?:\s|$)",text) is not None


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()


def fields(text, expected, hex_keys=(), token_keys=()):
    out={}
    for token in text.split():
        k,sep,v=token.partition('=')
        if not sep or k in out or k not in expected: raise ValueError('invalid or duplicate field '+token)
        if k in token_keys:
            if not re.fullmatch(r'[A-Za-z0-9_]+',v): raise ValueError('invalid token '+token)
            out[k]=v
        else:
            if not re.fullmatch(r'[0-9a-fA-F]+' if k in hex_keys else r'[0-9]+',v): raise ValueError('invalid value '+token)
            out[k]=int(v,16 if k in hex_keys else 10)
    if set(out)!=expected: raise ValueError('missing fields')
    return out


def bcd(value):
    return value>=0 and all(c in '0123456789' for c in f'{value:x}')


def valid_stage(mode,stage,bank):
    return bank==0 and 0<=stage<=0x0b if mode=='normal' else STAGE_BANKS.get(stage)==bank


def qualify(task, lines, returncode=0):
    errors=[]; events=[]; results=[]
    full_life=119 if task['mode']=='dm' else 192
    for line in lines:
        if 'LUA ERROR' in line.upper() or 'HARDWARE_OBSERVER_ERROR' in line or line.startswith('NATURAL_EVENT event=fault '):
            errors.append('native or observer error: '+line)
        try:
            if line.startswith('NATURAL_EVENT '):
                m=re.fullmatch(r'NATURAL_EVENT event=([a-z_]+) (.*)',line)
                if not m or m[1] not in FIELDS: raise ValueError('unknown event')
                events.append({'event':m[1],**fields(m[2],FIELDS[m[1]]|{'frame'},HEX,TOKENS)})
            elif line.startswith('NATURAL_RESULT '):
                results.append(fields(line[len('NATURAL_RESULT '):],RESULT_FIELDS,(),{'status','reason','goal','mode','speed'}))
        except ValueError as exc: errors.append('malformed marker: '+str(exc))
    if returncode!=0: errors.append('emulator exit='+str(returncode))
    if len(results)!=1:
        return {'status':'FAIL','reason':'missing_or_duplicate_terminal','errors':errors+['terminal marker count='+str(len(results))],'events':events}
    r=results[0]; status=r['status']; reason=r['reason']
    if status not in {'PASS','FAIL','INCOMPLETE'} or any(r[k]!=task[k] for k in ('goal','mode','speed','p1','p2')):
        errors.append('wrong case or status')
    if r['exceptions'] or r['reset']: errors.append('reset or exception observed')
    if any(a['frame']>b['frame'] for a,b in zip(events,events[1:])) or any(e['frame']>r['frame'] for e in events):
        errors.append('non-monotonic event time')
    current=None; group=None; completed=[]; matches={}; check={}; prompts={}; resumes={}; lifecycle={}
    for e in events:
        tag=e['event']; f=e['frame']
        if tag=='round_start':
            if current or e['round']!=len(completed)+1 or e['match']!=len(matches)+1:
                errors.append('unexpected round/match start');continue
            if (e['fighter']!=task['p1'] or not 1<=e['opponent']<=19 or (task['p2'] and e['opponent']!=task['p2']) or
                e['players']!=(3 if task['p2'] else 1) or e['speed']!=(0xa5 if task['speed']=='turbo' else 0) or
                not valid_stage(task['mode'],e['stage'],e['bank'])): errors.append('fighter, mode, speed or bank mismatch')
            if (e['life1'],e['life2'])!=(full_life,full_life) or not bcd(e['timer']) or e['timer'] not in ({0x98,0x99} if task['mode']=='normal' else {0x198,0x199,0x200}):
                errors.append('full-life/full-clock start not demonstrated')
            if group is None: group={'id':e['match'],'opponent':e['opponent'],'stage':e['stage'],'p1wins':0,'p2wins':0}
            if (e['match'],e['opponent'],e['stage'])!=(group['id'],group['opponent'],group['stage']): errors.append('match identity changed')
            if matches and len(matches) not in check: errors.append('next fight before prior match checkpoint')
            current=e
        elif tag=='round_end':
            if not current or (e['round'],e['match'])!=(current['round'],current['match']): errors.append('round end without corresponding full-life start');continue
            if (f-current['frame']!=e['duration'] or not 0<e['active']<=e['duration'] or e['loser'] not in (0,1,2,3) or
                not bcd(e['timer_min']) or e['timer_min']>current['timer'] or not 0<=e['life1_min']<=full_life or not 0<=e['life2_min']<=full_life or
                e['damaged'] not in (0,1) or not (min(e['life1_min'],e['life2_min'])<full_life or e['timer_min']<current['timer'])):
                errors.append('native active-frame/health/clock progression missing')
            if e['loser']==2: group['p1wins']+=1
            elif e['loser']==1: group['p2wins']+=1
            completed.append({'start':current,'end':e});current=None
        elif tag=='match_end':
            if current or not group or e['match']!=len(matches)+1 or not completed or completed[-1]['end']['frame']!=f:
                errors.append('match end without native final round');continue
            needed=1 if task['mode']=='dm' or (not task['p2'] and group['stage']==0x0a) else 2
            winner=1 if group['p1wins']>=needed else 2 if group['p2wins']>=needed else 0
            # A native Death Match draw (loser=3) is a completed match, not
            # an unknown outcome. Never infer a draw merely from no wins.
            if (e['winner']!=winner or (not winner and (task['mode']!='dm' or completed[-1]['end']['loser']!=3))
                or (task['mode']=='dm' and sum(c['start']['match']==e['match'] for c in completed)!=1)
                or e['rounds']!=len(completed) or
                any(e[k]!=group[k] for k in ('opponent','stage','p1wins','p2wins'))): errors.append('native match result not established')
            matches[e['match']]=e;group=None
        elif tag=='checkpoint':
            match=matches.get(e['match'])
            if not match or e['match'] in check or f<=match['frame'] or e['kind'] not in {'next_full_round','continue_prompt','ending','versus_result'}:
                errors.append('missing/ambiguous post-match checkpoint')
            else:
                k=e['kind']
                if k=='next_full_round' and (e['state']!=2 or e['result']!=0 or e['players']!=(3 if task['p2'] else 1) or
                        e['life1']!=full_life or e['life2']!=full_life or e['timer'] not in ({0x98,0x99} if task['mode']=='normal' else {0x198,0x199,0x200}) or
                        e['fighter']!=task['p1'] or not 1<=e['opponent']<=19 or task['p2'] and e['opponent']!=task['p2'] or
                        e['speed']!=(0xa5 if task['speed']=='turbo' else 0) or not valid_stage(task['mode'],e['stage'],e['bank'])):
                    errors.append('next full-life fight not demonstrated')
                elif k=='continue_prompt':
                    # DM Time Over can be a draw and still enter the native
                    # Continue prompt. Require the exact observed result
                    # phase and inactive players for a draw checkpoint.
                    draw_prompt=(task['mode']=='dm' and match['winner']==0 and
                        e['state']==9 and e['result']==7 and e['players']==0 and
                        any(p['event']=='phase' and p['frame']==f and
                            all(p[k]==e[k] for k in ('state','bank','stage','result','players'))
                            for p in events))
                    if e['state']!=9 or task['p2'] or (match['winner']!=2 and not draw_prompt):
                        errors.append('invalid native Continue prompt')
                elif k=='ending' and (e['state']!=7 or e['bank']!=0 or match['winner']!=1 or match['opponent']!=18):
                    errors.append('invalid native ending checkpoint')
                elif k=='versus_result' and (not task['p2'] or match['winner']==0 or e['state'] not in (1,3) or e['players']!=match['winner']):
                    errors.append('invalid versus post-match scene')
                check[e['match']]=e
        elif tag=='continue_prompt':
            prior=matches.get(e['match'])
            if not prior or prior['winner']!=2 or e['number']!=len(prompts)+1 or not any(p['event']=='phase' and p['frame']==f and p['state']==9 for p in events):
                errors.append('Continue was not preceded by a native loss and prompt')
            prompts[e['number']]=e
        elif tag=='continue_resume':
            prompt=prompts.get(e['number'])
            if not prompt or e['number'] in resumes or f<=prompt['frame']: errors.append('Continue resumed without prompt')
            resumes[e['number']]=e
        elif tag in ('ending','game_over','title_transition','title'):
            if tag in lifecycle: errors.append('duplicate lifecycle event '+tag)
            lifecycle[tag]=e
    if r['rounds']!=len(completed) or r['matches']!=len(matches) or r['continues']!=len(prompts): errors.append('terminal counts disagree with native events')
    if status=='PASS':
        expected_reason={'match':'complete_match','continue':'complete_continue','campaign':'complete_campaign'}[task['goal']]
        if reason!=expected_reason or not matches or len(check)!=len(matches) or current or group:
            errors.append('incomplete match evidence or inconsistent PASS')
        if matches and r['frame']-matches[max(matches)]['frame']<120: errors.append('post-result observation shorter than 120 frames')
        if task['goal']=='continue':
            qualified=False
            for number,prompt in prompts.items():
                resumed=resumes.get(number)
                if not resumed: continue
                if any(c['start']['frame']>=resumed['frame'] and c['start']['match']>prompt['match'] and
                       c['start']['match'] in check for c in completed): qualified=True
            if not qualified: errors.append('no full match completed after native Continue')
        if task['goal']=='campaign':
            wins=[m for m in matches.values() if m['winner']==1]
            tags=('ending','game_over','title_transition','title')
            if len(wins)<12 or not wins or wins[-1]['opponent']!=18 or any(t not in lifecycle for t in tags):
                errors.append('natural final boss/ending route incomplete')
            else:
                times=[lifecycle[t]['frame'] for t in tags]
                if times!=sorted(set(times)) or times[0]<=wins[-1]['frame'] or lifecycle['ending']['bank']!=0 or lifecycle['game_over']['bank']!=0 or lifecycle['title']['state']!=0 or lifecycle['title_transition']['state']!=15:
                    errors.append('invalid ending/game-over/title order')
                if r['ending_frames']<5000 or r['game_over_frames']<300 or times[1]-times[0]<r['ending_frames'] or times[2]-times[1]<r['game_over_frames'] or r['frame']-times[3]<120:
                    errors.append('ending or game-over frame coverage insufficient')
                if task['mode']=='normal' and {m['stage'] for m in wins}!=set(range(12)):
                    errors.append('not all twelve normal campaign stages won')
    if errors: status,reason='FAIL','invalid_or_failed_evidence'
    return {'status':status,'reason':reason,'errors':errors,'terminal':r,'rounds':completed,
            'matches':list(matches.values()),'checkpoints':list(check.values()),'continues':list(prompts.values()),
            'events':events}


def tasks(profiles,modes,speeds,fighters,opponents,goal):
    return [dict(profile=p,mode=m,speed=s,p1=a,p2=b,goal=goal)
            for p,m,s,a,b in itertools.product(profiles,modes,speeds,fighters,opponents)]


def run_case(case,args,out):
    name=f"{case['profile']}-{case['mode']}-{case['speed']}-p1-{case['p1']:02d}-p2-{case['p2']:02d}-{case['goal']}"
    path=out/name;path.mkdir();(path/'cfg').mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith('WHPR_') and k not in ('DRIVE_SCRIPT','TILES','OUT','GAME','CASE')}
    env.update(DRIVE_SCRIPT=str(HERE/'natural_gameplay.lua'),WHPR_NATURAL_P1=str(case['p1']),WHPR_NATURAL_P2=str(case['p2']),
               WHPR_NATURAL_MODE=case['mode'],WHPR_NATURAL_GOAL=case['goal'],WHPR_NATURAL_LIMIT=str(args.frames),
               WHPR_DECOR_SPEED=case['speed'],WHPR_NATURAL_VIDEO='1',WHPR_HW_EXCEPTIONS='1',WHPR_HW_ARM_FRAME='500')
    machine,bios=PROFILES[case['profile']];cart=['-cart','whpdm'] if machine=='aes' else ['whpdm']
    cmd=[str(args.mame),machine,'-bios',bios,*cart,'-hashpath',str(args.romset),'-rompath',f'{args.romset};{args.bios_dir}',
         '-noreadconfig','-noautosave','-cfg_directory',str(path/'cfg'),'-nvram_directory',str(path/'nvram'),
         '-skip_gameinfo','-video','none','-sound','none','-nothrottle','-debug','-debugger','none','-seconds_to_run',str(args.frames//59+30),
         '-autoboot_script',str(HERE/'drive.lua')]
    started=time.monotonic(); rc=None; error=None; log=path/'mame.log'
    with log.open('wb') as stream:
        try: rc=subprocess.run(cmd,cwd=path,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=args.timeout).returncode
        except (OSError,subprocess.TimeoutExpired) as exc: error=str(exc)
    if error:
        result={'status':'INCOMPLETE','reason':'runtime_unavailable_or_timeout','errors':[error]}
        # Preserve partial trace and observed floor alerts rather than hiding
        # them when the wall-clock budget expires. Without a terminal evidence
        # marker this cannot qualify a completed game.
        lines=log.read_text(encoding='utf-8',errors='replace').splitlines()
        partial=qualify(case,lines,rc or 0)
        result['partial_events']=partial.get('events',[])
        result['video_partial_alerts']=[line for line in lines if line.startswith('NATURAL_VIDEO event=floor_alert ')]
    else:
        lines=log.read_text(encoding='utf-8',errors='replace').splitlines()
        result=qualify(case,lines,rc)
        result['gameplay_status']=result['status']
        result['video']=qualify_video(case,lines,result)
        if result['video']['status']=='FAIL': result.update(status='FAIL',reason='video_or_bank_fault')
        elif result['status']=='PASS' and result['video']['status']!='PASS': result.update(status='INCOMPLETE',reason='video_coverage_incomplete')
    result.update(case=case,returncode=rc,log_sha256=digest(log),seconds=round(time.monotonic()-started,2))
    (path/'case.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mame',type=Path,required=True);p.add_argument('--romset',type=Path,required=True)
    p.add_argument('--bios-dir',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--expected-rom-sha256',required=True,help='expected SHA-256 of provided whpdm.zip (no auto-discovered ROM)')
    p.add_argument('--profiles',nargs='+',choices=tuple(PROFILES),default=list(PROFILES))
    p.add_argument('--modes',nargs='+',choices=('normal','dm'),default=['normal','dm'])
    p.add_argument('--speeds',nargs='+',choices=('standard','turbo'),default=['standard','turbo'])
    p.add_argument('--fighters',type=int,nargs='+',default=list(range(1,20)))
    p.add_argument('--opponents',type=int,nargs='+',default=[0],help='0 = native CPU; 1..19 = second controller fighter')
    p.add_argument('--goal',choices=('match','continue','campaign'),default='match')
    p.add_argument('--frames',type=int,default=240000);p.add_argument('--timeout',type=int,default=1800)
    p.add_argument('--workers',type=int,default=4)
    a=p.parse_args()
    for key in ('mame','romset','bios_dir','out'): setattr(a,key,getattr(a,key).resolve())
    if not 1<=a.workers<=8 or a.frames<20000 or a.timeout<=0: p.error('invalid worker, frame or wall budget')
    if any(not 1<=x<=19 for x in a.fighters) or any(not 0<=x<=19 for x in a.opponents):p.error('invalid fighter index')
    if a.goal!='match' and any(a.opponents):p.error('Continue and campaign automation currently support solo P1 only')
    if any(len(x)!=len(set(x)) for x in (a.profiles,a.modes,a.speeds,a.fighters,a.opponents)):p.error('duplicate matrix dimension')
    required_bios={PROFILES[p][0]+'.zip' for p in a.profiles}
    if not a.mame.is_file() or not all((a.bios_dir/n).is_file() for n in required_bios) or not all((a.romset/n).is_file() for n in ('whpdm.zip','neogeo.xml')):p.error('provide runnable MAME, requested BIOS ZIPs ('+', '.join(sorted(required_bios))+') and complete whpdm.zip/neogeo.xml')
    if not re.fullmatch(r'[0-9a-fA-F]{64}',a.expected_rom_sha256) or digest(a.romset/'whpdm.zip')!=a.expected_rom_sha256.lower():p.error('ROM-set hash mismatch')
    if a.out.exists() and any(a.out.iterdir()):p.error('use a fresh output directory')
    try: version=subprocess.run([str(a.mame),'-help'],capture_output=True,text=True,timeout=30)
    except (OSError,subprocess.TimeoutExpired) as exc: p.error('cannot start MAME: '+str(exc))
    if version.returncode or not supported_mame_help(version.stdout):p.error('native exception observer requires a runnable MAME 0.276 executable: '+version.stderr.strip()[:500])
    a.out.mkdir(parents=True,exist_ok=True)
    plan=tasks(a.profiles,a.modes,a.speeds,a.fighters,a.opponents,a.goal)
    evidence={'planned':len(plan),'pins':{'mame':digest(a.mame),'bios':{name:digest(a.bios_dir/name) for name in sorted(required_bios)},'rom':digest(a.romset/'whpdm.zip'),'xml':digest(a.romset/'neogeo.xml'),
                'scripts':{x:digest(HERE/x) for x in ('drive.lua','natural_gameplay.lua','natural_video.lua','natural_video_gate.py','hardware_exceptions.lua',Path(__file__).name)}},'cases':[]}
    print(f'Planned {len(plan)} independent input-only gameplay cases; no forced rounds.',flush=True)
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for f in as_completed([pool.submit(run_case,c,a,a.out) for c in plan]):
            result=f.result();evidence['cases'].append(result);print(result['case'],result['status'],result['reason'],flush=True)
    evidence['cases'].sort(key=lambda c:tuple(c['case'][k] for k in ('profile','mode','speed','p1','p2','goal')))
    evidence['counts']={s:sum(c['status']==s for c in evidence['cases']) for s in ('PASS','FAIL','INCOMPLETE')}
    evidence['video_coverage']=coverage(evidence['cases'])
    evidence['pass']=evidence['counts']['PASS']==len(plan)
    (a.out/'gameplay-results.json').write_text(json.dumps(evidence,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    return 0 if evidence['pass'] else 1


if __name__=='__main__': raise SystemExit(main())

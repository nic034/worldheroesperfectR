"""Independent verdicts for full-round raster, native bank and cadence evidence."""
import re

BANKS={0x15:2,0x16:3,0x17:4,0x18:4,0x19:5,0x1a:6,0x1b:5,0x1c:2}
FLOOR_LIMIT=8
FIELDS={
 'round': set('round stage bank active acks samples measured writes maxpx badframes outside bada6 resumes badresume maxcycles unmeasured pending_resume intervals zero one multiple max_zero_run update_total vblank_total'.split()),
 'floor_alert':set('round stage scanline expected actual delta interrupted_pc writer_pc ackcycles usp'.split()),
 'bank':set('stage oldbank newbank mask sr classifier'.split()),
}
HEX={'stage','interrupted_pc','writer_pc','usp','mask','sr','classifier'}


def parse(lines):
    out=[];errors=[]
    for line in lines:
        if not line.startswith('NATURAL_VIDEO '): continue
        try:
            match=re.fullmatch(r'NATURAL_VIDEO event=([a-z_]+) (.*)',line)
            if not match or match[1] not in FIELDS: raise ValueError('unknown video marker')
            tag=match[1];row={'event':tag}
            for token in match[2].split():
                k,sep,v=token.partition('=')
                if not sep or k in row or k not in FIELDS[tag]|{'frame'} or not re.fullmatch(r'[0-9a-fA-F]+' if k in HEX else r'[0-9]+',v):
                    raise ValueError('malformed field '+token)
                row[k]=int(v,16 if k in HEX else 10)
            if set(row)!=FIELDS[tag]|{'event','frame'}: raise ValueError('missing video fields')
            out.append(row)
        except ValueError as exc: errors.append(str(exc))
    if any(a['frame']>b['frame'] for a,b in zip(out,out[1:])): errors.append('video time moved backwards')
    return out,errors


def qualify_video(task,lines,gameplay):
    events,errors=parse(lines);gaps=[];alerts=[];rows={};edges=[]
    rounds={r['start']['round']:r for r in gameplay.get('rounds',[])}
    start_events={e['round']:e for e in gameplay.get('events',[]) if e['event']=='round_start'}
    terminal=gameplay.get('terminal',{})
    for e in events:
        if terminal and e['frame']>terminal['frame']: errors.append('video event after terminal')
        if e['event']=='round':
            rid=e['round']
            if rid in rows or rid not in rounds:
                errors.append('duplicate or orphan video round %d'%rid);continue
            rows[rid]=e;start,end=rounds[rid]['start'],rounds[rid]['end']
            if (e['stage'],e['bank'],e['active'],e['frame'])!=(start['stage'],start['bank'],end['active'],end['frame']):
                errors.append('video round identity mismatch %d'%rid)
            if (e['active']<1 or e['intervals']>e['active']-1 or e['zero']+e['one']+e['multiple']!=e['intervals'] or
                e['max_zero_run']>e['zero'] or bool(e['max_zero_run'])!=bool(e['zero']) or e['update_total']<e['one']+2*e['multiple'] or
                (not e['multiple'] and e['update_total']!=e['one'])):
                errors.append('contradictory cadence counts %d'%rid)
            if e['intervals']<max(1,(e['active']-1)*94/100) or not e['update_total'] or not e['vblank_total']:
                gaps.append('insufficient native cadence observation %d'%rid)
            if task['mode']=='dm':
                if (e['measured']>e['active'] or e['samples']<e['measured'] or e['samples']>2*e['acks'] or e['writes']>e['acks'] or
                    e['resumes']>e['writes'] or e['badresume']>e['resumes'] or e['bada6']>e['acks'] or e['outside']>e['writes'] or
                    e['badframes']>e['measured'] or e['maxpx']>256 or bool(e['badframes'])!=(e['maxpx']>FLOOR_LIMIT) or e['pending_resume']>1):
                    errors.append('contradictory raster counts %d'%rid)
                if e['maxpx']>FLOOR_LIMIT or any(e[k] for k in ('badframes','badresume','outside','bada6')):
                    alerts.append({'round':rid,'kind':'raster_fault','metrics':e})
                if (e['measured']<max(1,e['active']*170/180) or not e['writes'] or not e['resumes'] or not e['maxcycles'] or e['pending_resume']):
                    gaps.append('insufficient full-round raster observation %d'%rid)
            elif any(e[k] for k in ('acks','samples','measured','writes','maxpx','badframes','outside','bada6','resumes','badresume','maxcycles','unmeasured','pending_resume')):
                errors.append('DM raster counters in Normal round')
        elif e['event']=='floor_alert':
            start=start_events.get(e['round']);end=rounds.get(e['round'],{}).get('end',{})
            delta=abs(e['expected']-e['actual']);delta=min(delta,512-delta)
            if (task['mode']!='dm' or not start or start['stage']!=e['stage'] or e['frame']<start['frame'] or
                (end and e['frame']>end['frame']) or not 24<=e['scanline']<240 or not 0<=e['expected']<512 or
                not 0<=e['actual']<512 or delta!=e['delta'] or delta<=FLOOR_LIMIT): errors.append('invalid floor alert')
            else: alerts.append({'kind':'floor_scanline',**e})
    for rid,row in rows.items():
        captured=[e for e in events if e['event']=='floor_alert' and e['round']==rid]
        if len({e['frame'] for e in captured})!=row['badframes'] or len(captured)!=row['badframes'] or any(e['delta']>row['maxpx'] for e in captured):
            errors.append('floor alert count mismatch %d'%rid)
    if set(rows)!=set(rounds): gaps.append('missing one or more completed-round video summaries')
    # The strict protected bank write is expected between adjacent native solo
    # DM victories and subsequent active entries. A loss followed by Continue,
    # versus handoff or terminal ending is a different native routing contract.
    if task['mode']=='dm' and task['p2']==0:
        matches={m['match']:m for m in gameplay.get('matches',[])}
        for c in gameplay.get('checkpoints',[]):
            m=matches.get(c['match'])
            if not m or m['winner']!=1 or c['kind']!='next_full_round': continue
            candidates=[e for e in events if e['event']=='bank' and m['frame']<e['frame']<=c['frame']]
            edge={'from':m['stage'],'to':c['stage'],'match':m['match'],'writes':candidates};edges.append(edge)
            if len(candidates)!=1:
                gaps.append('missing/ambiguous native bank write after match %d'%m['match']);continue
            e=candidates[0]
            if (e['stage']!=c['stage'] or e['oldbank']!=BANKS.get(m['stage']) or e['newbank']!=BANKS.get(c['stage']) or
                e['mask']!=0xffff or e['sr']&0x0700!=0x0700 or m['stage'] in (0x17,0x18) and e['classifier']!=0x2f9e3e):
                alerts.append({'kind':'bank_transition_fault',**edge})
    if not rounds: gaps.append('no completed natural round')
    status='FAIL' if errors or alerts else 'INCOMPLETE' if gaps or gameplay['status']!='PASS' else 'PASS'
    return {'status':status,'errors':errors,'gaps':gaps,'alerts':alerts,'rounds':list(rows.values()),'native_edges':edges,
            'scope':'DM electrical raster samples and native solo win-bank transitions; Normal/DM cadence recorded, no slowdown threshold or visual/audio qualification'}


def coverage(cases):
    """Deduplicate only strictly passing native solo-win edges; retain failures.

    This is observed coverage, never the number of cases requested. A failed
    duplicate still remains in the alert list and cannot be masked by a pass.
    """
    cells={(profile,speed):{'qualified':set(),'observed':set(),'faults':set()} for profile in ('aes','mvs') for speed in ('standard','turbo')}
    alerts=[];counts={s:0 for s in ('PASS','FAIL','INCOMPLETE','NOT_RUN')}
    for result in cases:
        v=result.get('video');counts[v['status'] if v else 'NOT_RUN']+=1
        if not v:
            for marker in result.get('video_partial_alerts',[]): alerts.append({'case':result['case'],'alert':{'kind':'unqualified_partial_floor_alert','marker':marker}})
            continue
        case=result['case'];cell=cells[(case['profile'],case['speed'])]
        for e in v['native_edges']:
            edge=(e['from'],e['to']);cell['observed'].add(edge)
            if result['status']=='PASS' and v['status']=='PASS': cell['qualified'].add(edge)
        for a in v['alerts']:
            alerts.append({'case':case,'alert':a})
            if a['kind']=='bank_transition_fault':cell['faults'].add((a['from'],a['to']))
        # A failed/unfinished case does not qualify any transition, even if an
        # individual bank event happened before the problem.
    rows=[]
    all_edges={(a,b) for a in BANKS for b in BANKS}
    for (profile,speed),c in cells.items():
        good=c['qualified']-c['faults']
        rows.append({'profile':profile,'speed':speed,'qualified':len(good),'observed':len(c['observed']),
            'edges':sorted(good),'unqualified_edges':sorted(all_edges-good),'bank_fault_edges':sorted(c['faults'])})
    return {'video_counts':counts,'native_dm_edges':rows,'alerts':alerts,
            'scope':'observed natural solo-win handoffs; no directed-stage forcing; not a replacement for the strict 64-edge raster gate'}

#!/usr/bin/env python3
"""Fail closed on the independent floor producer audit, never qualify an empty trace."""
import re
from pathlib import Path

FIELDS=('loops','rows','plain','wave','user','flag_changes','errors','incomplete')

def analyze(log):
    if '[LUA ERROR]' in log:
        return {'status':'INCOMPLETE','reason':'Lua observer error'}
    lines=[line for line in log.splitlines() if line.startswith('FLOOR_LOOP ')]
    if len(lines)!=1:
        return {'status':'INCOMPLETE','reason':'missing or duplicate floor producer summary'}
    match=re.fullmatch(r'FLOOR_LOOP ((?:[a-z_]+=\d+ ?)+)',lines[0])
    if not match:
        return {'status':'INCOMPLETE','reason':'malformed floor producer summary'}
    items=re.findall(r'([a-z_]+)=(\d+)',match[1])
    try:
        if len(items)!=len(FIELDS) or {k for k,_ in items}!=set(FIELDS):
            raise ValueError('invalid summary')
        counts=dict((k,int(v)) for k,v in items)
        if counts['loops']<=0:
            return dict(status='INCOMPLETE',reason='no observed producer loop',**counts)
        if counts['incomplete'] or counts['rows'] != 80*counts['loops'] or counts['plain']+counts['wave']!=79*counts['loops']:
            return dict(status='FAIL',reason='incomplete or inconsistent rows',**counts)
        if counts['user'] or counts['flag_changes'] or counts['errors']:
            return dict(status='FAIL',reason='unsafe stack/flag or arithmetic mismatch',**counts)
        return dict(status='PASS',**counts)
    except ValueError as exc:
        return dict(status='INCOMPLETE',reason=str(exc))

if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('log',type=Path);a=p.parse_args()
    result=analyze(a.log.read_text(errors='replace'));print(json.dumps(result,indent=2))
    raise SystemExit(0 if result['status']=='PASS' else 1)

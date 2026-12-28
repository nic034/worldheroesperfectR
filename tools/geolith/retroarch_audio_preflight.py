#!/usr/bin/env python3
"""Read only selected audio settings in explicitly ordered RetroArch configs.

This is a field-report helper, not a RetroArch configuration parser. It
does not discover or change settings, launch RetroArch, resolve #includes,
or observe runtime hotkeys, system mixer, Bluetooth/HDMI device or speakers.
"""
import argparse
import json
import math
from pathlib import Path
import re
import sys

KEYS = {
    'audio_enable','audio_mute_enable','audio_volume','audio_driver',
    'audio_mixer_mute_enable','audio_mixer_volume','input_audio_mute',
    'input_audio_mute_btn','input_audio_mute_axis','input_enable_hotkey',
    'input_enable_hotkey_btn','input_enable_hotkey_axis',
}
ASSIGN = re.compile(r'^\s*([a-zA-Z0-9_]+)\s*=\s*(?:"([^"]*)"|([^#\s]+))\s*(?:#.*)?$')

def inspect(paths):
    effective={}
    warnings=[]
    for index,path in enumerate(paths):
        for lineno,line in enumerate(path.read_text(encoding='utf-8-sig',errors='replace').splitlines(),1):
            if line.lstrip().startswith('#include'):
                warnings.append({'layer':index,'line':lineno,'reason':'include_not_resolved'})
                continue
            match=ASSIGN.match(line)
            if match and match[1] in KEYS:
                effective[match[1]]={'value':match[2] if match[2] is not None else match[3],
                                     'layer':index,'line':lineno}
    def value(key):
        return effective.get(key,{}).get('value','').lower()
    blockers=[]
    if value('audio_enable')=='false':blockers.append('audio_disabled')
    if value('audio_mute_enable')=='true':blockers.append('global_audio_muted')
    if value('audio_driver') in ('null','none'):blockers.append('null_audio_driver')
    if value('audio_volume'):
        try:
            v=float(value('audio_volume'))
            if not math.isfinite(v):warnings.append({'reason':'invalid_audio_volume'})
            elif v<=-60:blockers.append('very_low_audio_volume')
        except ValueError:warnings.append({'reason':'invalid_audio_volume'})
    if value('audio_mixer_mute_enable')=='true':
        warnings.append({'reason':'mixer_muted_not_necessarily_core_audio'})
    if any(value(k) not in ('','nul','none','-1') for k in ('input_audio_mute','input_audio_mute_btn','input_audio_mute_axis')):
        warnings.append({'reason':'mute_hotkey_assigned_check_runtime'})
    status='BLOCKER' if blockers else ('CHECK' if warnings else 'NO_EXPLICIT_BLOCKER')
    return {'status':status,'blockers':blockers,'warnings':warnings,'effective':effective,
            'limit':'Explicit settings only; missing keys are unknown, not proof of working audio.'}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cfg',type=Path,nargs='+',help='global then active overrides, in applied order')
    args=parser.parse_args()
    result=inspect(args.cfg)
    print(json.dumps(result,indent=2))
    return int(bool(result['blockers']))

if __name__=='__main__':sys.exit(main())

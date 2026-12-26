#!/usr/bin/env python3
"""ROM-free negative controls for the input-only gameplay bench.

The Lua observer runs in a read-only synthetic host; this is not a game replay.
"""
import re
from pathlib import Path
import unittest
from test_raster_probe import LuaRuntime
import test_natural_gameplay as gate

SCRIPT=Path(__file__).with_name('natural_gameplay.lua')
TASK={'profile':'mvs','mode':'dm','speed':'standard','p1':5,'p2':0,'goal':'match'}


def marker(tag,frame,**fields):
    return 'NATURAL_EVENT event='+tag+' frame='+str(frame)+' '+' '.join(f'{k}={v:x}' if k in gate.HEX else f'{k}={v}' for k,v in fields.items())


def terminal(task,*,rounds=1,matches=1,continues=0,frame=3500,status='PASS',reason='complete_match',ending_frames=0,game_over_frames=0,exceptions=0,reset=0):
    values={k:task[k] for k in ('goal','mode','speed','p1','p2')}
    values.update(status=status,reason=reason,rounds=rounds,matches=matches,continues=continues,ending_frames=ending_frames,game_over_frames=game_over_frames,frame=frame,exceptions=exceptions,reset=reset)
    return 'NATURAL_RESULT '+' '.join(f'{k}={v}' for k,v in values.items())


def fight(task, r=1, match=1, start=2000, stage=None, opponent=6, loser=2, life1=None, life2=None, timer=None):
    stage=(0x15 if task['mode']=='dm' else 0) if stage is None else stage
    timer=(0x199 if task['mode']=='dm' else 0x99) if timer is None else timer
    full=119 if task['mode']=='dm' else 192
    life1=full if life1 is None else life1;life2=full if life2 is None else life2
    return [marker('round_start',start,round=r,match=match,fighter=task['p1'],opponent=opponent,stage=stage,
                   bank=gate.STAGE_BANKS[stage] if task['mode']=='dm' else 0,life1=life1,life2=life2,timer=timer,players=3 if task['p2'] else 1,speed=0xa5 if task['speed']=='turbo' else 0),
            marker('round_end',start+600,round=r,match=match,loser=loser,active=600,duration=600,timer_min=timer-1,life1_min=100 if task['mode']=='dm' else 150,life2_min=50,damaged=1)]


def checkpoint(task,frame,match,kind='next_full_round',stage=None,opponent=6):
    stage=(0x15 if task['mode']=='dm' else 0) if stage is None else stage
    return marker('checkpoint',frame,match=match,kind=kind,state=7 if kind=='ending' else 2,
        bank=0 if kind=='ending' or task['mode']=='normal' else gate.STAGE_BANKS[stage],stage=stage,result=0,
        players=3 if task['p2'] else 1,life1=119 if task['mode']=='dm' else 192,life2=119 if task['mode']=='dm' else 192,timer=0x199 if task['mode']=='dm' else 0x99,
        fighter=task['p1'],opponent=opponent,speed=0xa5 if task['speed']=='turbo' else 0)


def one_match(task=TASK,stage=None,loser=2,opponent=6):
    stag=(0x15 if task['mode']=='dm' else 0) if stage is None else stage
    lines=fight(task,stage=stag,opponent=opponent,loser=loser)
    rounds=1
    if task['mode']=='normal':
        lines+=fight(task,r=2,start=3000,stage=stag,opponent=opponent,loser=loser);rounds=2
    end=3600 if rounds==2 else 2600
    lines += [marker('match_end',end,match=1,winner=3-loser,rounds=rounds,opponent=opponent,stage=stag,p1wins=rounds if loser==2 else 0,p2wins=rounds if loser==1 else 0),
              checkpoint(task,end+120,1,stage=stag,opponent=opponent),terminal(task,rounds=rounds,frame=end+120)]
    return lines


# The host exposes no write method on emulated RAM. The native API adapter is
# exercised against full-life round, result, post-result and Continue signals.
HOST=r'''
local config={WHPR_NATURAL_P1='5',WHPR_NATURAL_P2=(CASE=='versus_turbo' and '7' or '0'),WHPR_NATURAL_MODE=(CASE=='normal_two_rounds' and 'normal' or 'dm'),WHPR_DECOR_SPEED=(CASE=='versus_turbo' and 'turbo' or 'standard'),WHPR_NATURAL_GOAL=(CASE=='continue_route' and 'continue' or 'match'),WHPR_NATURAL_LIMIT='20000',WHPR_NATURAL_VIDEO='1'}
os.getenv=function(k) return config[k] end
local output={}; print=function(...) local x={...};for i,v in ipairs(x) do x[i]=tostring(v) end;output[#output+1]=table.concat(x,'\t') end
local callbacks,scheduled,taps={}, {}, {};local f=0;local stopped=false
local values={};local state={CURPC={value=0}}
local mem={};function mem:read_u8(a) return values[a] or 0 end;function mem:read_u16(a) return values[a] or 0 end
function mem:install_write_tap(a,b,name,fn) taps[name]=fn;return fn end
local buttons=setmetatable({},{__index=function() return {set_value=function() end} end})
local function noop() end
local h={mem=mem,cpu={state=state},aes=true,J1=function()return buttons end,J2=function()return buttons end,p1=noop,p2=noop,coin=noop,start1=noop,start2=noop,
  m={exit=function()stopped=true end},frame=function()return f end,at=function(frame,fn)scheduled[#scheduled+1]={frame,fn}end}
local reset;emu={register_frame_done=function(fn) callbacks[#callbacks+1]=fn end,add_machine_reset_notifier=function(fn)reset=fn;return fn end,add_machine_stop_notifier=function(fn)return fn end}
dofile=function(file)
 if file:match('natural_video%.lua$') then
  return function()
   local rid,active
   return {begin=function(id,stage,bank,dm)assert(not rid);rid=id;active=0;print('MOCK_VIDEO_BEGIN '..id)end,
           tick=function()assert(rid);active=active+1 end,
           finish=function(n)assert(rid and n==active);print('MOCK_VIDEO_END '..rid..' '..n);rid=nil end}
  end
 end
 return function(_,emit,counts) counts.cpu_exceptions=0;return {sample=noop,finish=function()return {healthy=true,observer_errors=0,startup_closed=true,last_poll_frame=f}end} end end
assert(load(PROBE,'@mock/natural_gameplay.lua'))()(h)
local dm=config.WHPR_NATURAL_MODE=='dm';local vs=CASE=='versus_turbo';local players=vs and 3 or 1
local function menu()
 values[0x10b070]=5;values[0x10b071]=7;values[0x10b408]=players;state.CURPC.value=0x1e1a6;taps.natural_cursor();state.CURPC.value=0
end
local function mode()
 state.CURPC.value=0x24220a;values[0x10c555]=dm and players or 0;taps.natural_mode();state.CURPC.value=0
end
local function combat(stage,first)
 values[0x10b004]=2;values[0x10b408]=players;values[0x10c120]=0;values[0x10c1da]=0;values[0x105f00]=dm and 1 or 0
 values[0x105f02]=dm and 2 or 0;values[0x10b005]=stage;values[0x106004]=5;values[0x106104]=vs and 7 or 6
 values[0x10600c]=first and (dm and 119 or 192) or (dm and 100 or 150);values[0x10610c]=first and (dm and 119 or 192) or 50
 values[0x105f04]=first and 0x199 or 0x198;values[0x10c109]=first and 0x99 or 0x98;values[0x105f80]=vs and 0xa5 or 0
end
for frame=0,6000 do
 f=frame
 if f==1000 then menu() end
 if f==1400 then mode() end
 if f>=1900 and f<2500 then combat(dm and 0x15 or 0,f==1900) end
 if CASE=='bad_start' and f==1900 then values[0x10600c]=1 end
 if f==2500 then values[0x10c1da]=3;values[0x10c130]=CASE=='continue_route' and 1 or 2 end
 if CASE=='continue_route' then
   if f==2600 then values[0x10b004]=9 end
   if f==2800 then menu() end
   if f==3100 then mode() end
   if f>=3500 and f<4100 then combat(0x15,f==3500) end
   if f==4100 then values[0x10c1da]=3;values[0x10c130]=2 end
   if f==4500 then combat(0x15,true) end
 elseif CASE=='normal_two_rounds' then
   if f>=2900 and f<3500 then combat(0,f==2900) end
   if f==3500 then values[0x10c1da]=3;values[0x10c130]=2 end
   if f==3900 then combat(1,true) end
 elseif vs and f==2600 then values[0x10b004]=3;values[0x10b408]=1
 elseif CASE=='dm_interstitial' and f==2600 then values[0x10b004]=7;values[0x10c1da]=7
 elseif not vs and f==2900 then combat(0x15,true) end
 if CASE=='reset' and f==2100 then reset() end
 for _,fn in ipairs(callbacks) do fn() end
 for _,e in ipairs(scheduled) do if e[1]==f then e[2]() end end
 if stopped then break end
end
AUDIT_OUTPUT=table.concat(output,'\n')
'''


class NaturalGameplayTests(unittest.TestCase):
    def test_dm_result_state_7_is_not_an_ending(self):
        output=LuaRuntime().run(SCRIPT.read_text(), 'dm_interstitial', HOST).splitlines()
        result=gate.qualify(TASK,output)
        self.assertEqual(result['status'],'PASS',str(result.get('errors')))
        self.assertEqual([x['kind'] for x in result['checkpoints']],['next_full_round'])
        self.assertTrue(any(x.get('state')==7 and x.get('bank')==2 for x in result['events']))

    def test_native_mame_banner(self):
        self.assertTrue(gate.supported_mame_help("MAME v0.276 (unknown)\nCopyright MAMEdev and contributors\n"))
        self.assertTrue(gate.supported_mame_help("MAME 0.276\n"))
        for text in ("MAME v0.277 (unknown)","MAME v0.2761","MAME v0.276.1","Some tool 0.276"):
            self.assertFalse(gate.supported_mame_help(text))

    def test_matrix_has_152_solo_and_2888_versus_cases(self):
        common=(['aes','mvs'],['normal','dm'],['standard','turbo'],range(1,20))
        self.assertEqual(len(gate.tasks(*common,[0],'match')),152)
        self.assertEqual(len(gate.tasks(*common,range(1,20),'match')),2888)

    def test_native_deathmatch_shared_health_pool(self):
        self.assertEqual(gate.qualify(TASK,one_match())['status'],'PASS')
        wrong=[x.replace('life1=119','life1=192').replace('life2=119','life2=192') for x in one_match()]
        self.assertEqual(gate.qualify(TASK,wrong)['status'],'FAIL')

    def test_dm_native_full_match_passes(self):
        self.assertEqual(gate.qualify(TASK,one_match())['status'],'PASS')

    def test_native_dm_draw_continue_prompt_and_negative_controls(self):
        frame=2850
        prompt=marker('checkpoint',frame,match=1,kind='continue_prompt',
            state=9,bank=2,stage=0x15,result=7,players=0,life1=119,life2=119,
            timer=0,fighter=0,opponent=0,speed=0)
        phase=marker('phase',frame,state=9,bank=2,stage=0x15,result=7,players=0)
        result=marker('match_end',2600,match=1,winner=0,rounds=1,
            opponent=6,stage=0x15,p1wins=0,p2wins=0)
        lines=fight(TASK,loser=3)+[result,phase,prompt,terminal(TASK,frame=frame)]
        self.assertEqual(gate.qualify(TASK,lines)['status'],'PASS')
        bads=[
            [l.replace('loser=3','loser=0') for l in lines],
            [l.replace('result=7','result=6') for l in lines],
            [l.replace('players=0','players=1') for l in lines],
            [l for l in lines if l!=phase],
        ]
        for bad in bads:
            self.assertEqual(gate.qualify(TASK,bad)['status'],'FAIL')
        # A draw alone does not qualify an accepted Continue and another match.
        task={**TASK,'goal':'continue'}
        self.assertEqual(gate.qualify(task,lines[:-1]+[terminal(task,frame=frame,
            reason='complete_continue')])['status'],'FAIL')

    def test_normal_requires_two_won_rounds(self):
        task={**TASK,'mode':'normal'};self.assertEqual(gate.qualify(task,one_match(task))['status'],'PASS')
        short=fight(task)+[marker('match_end',2600,match=1,winner=1,rounds=1,opponent=6,stage=0,p1wins=1,p2wins=0),checkpoint(task,2720,1),terminal(task)]
        self.assertEqual(gate.qualify(task,short)['status'],'FAIL')

    def test_entry_only_is_not_full_match(self):
        lines=fight(TASK)[:1]+[terminal(TASK,rounds=0,matches=0)]
        self.assertEqual(gate.qualify(TASK,lines)['status'],'FAIL')

    def test_partial_life_or_timer_fails(self):
        for a,b in (('life1=119','life1=10'),('timer=199','timer=1')):
            with self.subTest(a=a): self.assertEqual(gate.qualify(TASK,[l.replace(a,b) for l in one_match()])['status'],'FAIL')

    def test_no_actual_progress_is_rejected(self):
        lines=[l.replace('timer_min=198','timer_min=199').replace('life1_min=100','life1_min=119').replace('life2_min=50','life2_min=119') for l in one_match()]
        self.assertEqual(gate.qualify(TASK,lines)['status'],'FAIL')

    def test_wrong_speed_mode_fighter_or_bank_fails(self):
        for a,b in (('speed=00','speed=a5'),('fighter=5','fighter=6'),('bank=2','bank=5'),('players=1','players=3')):
            # Our synthetic start emits speed=0, not zero-padded 00.
            if a=='speed=00': a='speed=0'
            with self.subTest(a=a): self.assertEqual(gate.qualify(TASK,[l.replace(a,b) for l in one_match()])['status'],'FAIL')

    def test_incomplete_bot_attempt_is_not_a_pass(self):
        self.assertEqual(gate.qualify(TASK,[terminal(TASK,matches=0,rounds=0,status='INCOMPLETE',reason='frame_budget')])['status'],'INCOMPLETE')

    def test_native_exception_or_reset_or_process_failure_rejected(self):
        for change in ('exceptions=1','reset=1'):
            a=change.split('=')[0]+'=0';self.assertEqual(gate.qualify(TASK,[x.replace(a,change) for x in one_match()])['status'],'FAIL')
        self.assertEqual(gate.qualify(TASK,one_match(),9)['status'],'FAIL')

    def test_missing_post_result_observation_rejected(self):
        self.assertEqual(gate.qualify(TASK,[l for l in one_match() if 'event=checkpoint ' not in l])['status'],'FAIL')
        self.assertEqual(gate.qualify(TASK,one_match()[:-1]+[terminal(TASK,frame=2610)])['status'],'FAIL')

    def test_next_scene_requires_full_life_not_only_result_marker(self):
        lines=[l.replace('life1=119','life1=10') if 'event=checkpoint ' in l else l for l in one_match()]
        self.assertEqual(gate.qualify(TASK,lines)['status'],'FAIL')

    def test_no_faked_campaign_pass_from_single_victory(self):
        task={**TASK,'goal':'campaign'}
        self.assertEqual(gate.qualify(task,one_match(task)[:-1]+[terminal(task,reason='complete_campaign',ending_frames=5000,game_over_frames=300)])['status'],'FAIL')

    def test_full_campaign_evidence_accepted_only_after_active_rounds_and_ending(self):
        task={**TASK,'goal':'campaign'};lines=[]
        for n in range(1,13):
            base=n*1000;opponent=18 if n==12 else n
            lines+=fight(task,r=n,match=n,start=base,opponent=opponent)
            lines+=[marker('match_end',base+600,match=n,winner=1,rounds=n,opponent=opponent,stage=0x15,p1wins=1,p2wins=0),checkpoint(task,base+720,n,kind='ending' if n==12 else 'next_full_round',opponent=opponent)]
        lines += [marker('ending',12720,bank=0),marker('game_over',18000,bank=0),marker('title_transition',18500,state=15),marker('title',18600,state=0),terminal(task,rounds=12,matches=12,frame=18720,reason='complete_campaign',ending_frames=5000,game_over_frames=300)]
        self.assertEqual(gate.qualify(task,lines)['status'],'PASS')
        self.assertEqual(gate.qualify(task,[x.replace('ending_frames=5000','ending_frames=3') for x in lines])['status'],'FAIL')

    def test_mock_lua_full_game_lifecycle(self):
        source=SCRIPT.read_text(encoding='utf-8');lua=LuaRuntime()
        for case,task in (('dm_match',TASK),('normal_two_rounds',{**TASK,'mode':'normal'}),('continue_route',{**TASK,'goal':'continue'}),('versus_turbo',{**TASK,'p2':7,'speed':'turbo'})):
            with self.subTest(case=case):
                output=lua.run(source,case,HOST).splitlines()
                r=gate.qualify(task,output)
                self.assertEqual(r['status'],'PASS',str(r.get('errors'))+' '+str(output[-8:]))
                self.assertEqual([x for x in output if x.startswith('MOCK_VIDEO_END ')], ['MOCK_VIDEO_END '+str(v['start']['round'])+' '+str(v['end']['active']) for v in r['rounds']])

    def test_mock_lua_rejects_bad_start_and_reset(self):
        source=SCRIPT.read_text(encoding='utf-8');lua=LuaRuntime()
        for case,status in (('bad_start','INCOMPLETE'),('reset','FAIL')):
            with self.subTest(case=case):
                output=lua.run(source,case,HOST).splitlines()
                self.assertEqual(gate.qualify(TASK,output)['status'],status,str(output[-8:]))

    def test_no_game_state_injection_api_in_observer(self):
        # Also enforced by the synthetic host exposing no memory-write method.
        text=SCRIPT.read_text(encoding='utf-8')
        self.assertIsNone(re.search(r'\b(?:write_u(?:8|16|32)|write_direct|set_state)\s*\(',text))


if __name__=='__main__': unittest.main()

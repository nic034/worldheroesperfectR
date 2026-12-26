#!/usr/bin/env python3
"""ROM-free video telemetry tests, including the actual Lua tap callbacks."""
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from test_raster_probe import LuaRuntime
from test_natural_gameplay_gate import TASK, one_match, marker, terminal, fight, checkpoint
from test_natural_gameplay import qualify, run_case
from natural_video_gate import qualify_video, coverage, HEX


def video(tag,frame,**fields):
    return 'NATURAL_VIDEO event='+tag+' frame='+str(frame)+' '+' '.join(f'{k}={v:x}' if k in HEX else f'{k}={v}' for k,v in fields.items())


def summary(round=1,frame=2600,stage=0x15,bank=2,active=600,**changes):
    d=dict(round=round,stage=stage,bank=bank,active=active,acks=active*80,samples=active*75,measured=active-1,writes=active*75,maxpx=0,
           badframes=0,outside=0,bada6=0,resumes=active*75,badresume=0,maxcycles=90,unmeasured=1,pending_resume=0,intervals=active-1,
           zero=0,one=active-1,multiple=0,max_zero_run=0,update_total=active-1,vblank_total=active-1)
    d.update(changes);return video('round',frame,**d)


def bank(stage=0x15,old=2,new=2,frame=2700,**changes):
    d=dict(stage=stage,oldbank=old,newbank=new,mask=0xffff,sr=0x2700,classifier=0x2f9e3e);d.update(changes)
    return video('bank',frame,**d)


def alert(delta=12,frame=2390,**changes):
    d=dict(round=1,stage=0x15,scanline=160,expected=20,actual=20+delta,delta=delta,interrupted_pc=0x1234,writer_pc=0x10eab0,ackcycles=90,usp=0x108600)
    d.update(changes);return video('floor_alert',frame,**d)


# Execute the actual read-only taps. No RAM write API is supplied. The host
# synthesizes IRQ inputs, not commercial gameplay or recorded match evidence.
HOST=r'''
local taps,schedule,trace={}, {}, {};local f=0;local t=0;local line=160;local expected=20;local actual=20;local offset=0x8432
local state={CURPC={value=0},SR={value=0x2200},USP={value=0x108600},A6={value=0x108000},SP={value=0x10f000}}
local mem={};function mem:read_u8(a) return ({[0x10b004]=2,[0x10b005]=0x15,[0x105f02]=2})[a] or 0 end
function mem:read_u16(a) if a==0x3c0006 then return (line+0xf8)<<7 elseif a==0x108532 then return CASE=='paired' and 0x0301 or 0 elseif a==0x10f000 then return 0 else return expected<<7 end end
function mem:read_u32(a) return a==0x10eb0c and 0x2f9e3e or 0x1234 end
function mem:install_write_tap(a,b,name,fn) taps[name]=fn;return fn end
function mem:install_read_tap(a,b,name,fn) taps[name]=fn;return fn end
local vram={read=function(_,a)return actual<<7 end};local addr={read=function()return offset end}
local h={aes=CASE~='late_bank',mem=mem,cpu={state=state},m={devices={[':spritegen']={items={['0/m_videoram']=vram,['0/m_vram_offset']=addr}}},time={as_double=function()return t/12000000 end}},frame=function()return f end,at=function(at,fn)schedule[at]=fn end}
emu={item=function(x)return x end};print=function(s)trace[#trace+1]=s end
local probe=assert(load(PROBE,'@mock/natural_video.lua'))()(h)
if CASE=='late_bank' then assert(not taps.natural_video_bank);f=1000;schedule[1000]();assert(taps.natural_video_bank) end
f=2000;probe.begin(1,0x15,2,true);probe.tick()
local function ack(n,valid)
 line=n;state.USP.value=valid and 0x108600 or 0x1086a0;state.CURPC.value=0x10ea80;state.SR.value=0x2200;t=t+130;taps.natural_video_irq(0,2,0xffff)
end
for i=1,599 do
 f=2000+i;offset=0x8432;actual=20;ack(160,true)
 if CASE=='outside_write' and i==200 then state.USP.value=0x1086a0 end
 state.CURPC.value=CASE=='paired' and 0x2f2c0 or 0x10eab0;t=t+90;taps.natural_video_data(0,actual<<7,0xffff)
 state.CURPC.value=0x1234;state.SR.value=0
 if CASE=='bad_resume' and i==400 then offset=0x8000;taps.natural_video_read() else taps.natural_video_addr() end
 if CASE=='floor_late' and i==400 then actual=32 end
 ack(CASE=='paired' and 162 or 161,false)
 state.CURPC.value=0xe7b2;taps.natural_video_update(0,0,0xff)
 state.CURPC.value=0x9250;taps.natural_video_irq(0,4,0xffff)
 if CASE=='zero_cadence' then -- do not use this fixture for native cadence absence; tested in parser below.
 end
 probe.tick()
end
f=2600;probe.finish(600)
f=2700;state.CURPC.value=0x04d5fa;state.SR.value=0x2700;taps.natural_video_bank(0,2,0xffff)
AUDIT_OUTPUT=table.concat(trace,'\n')
'''


class NaturalVideoTests(unittest.TestCase):
    def result(self,lines,task=TASK,game=None):
        game=qualify(task,one_match(task)) if game is None else game
        return qualify_video(task,lines,game)
    def test_complete_dm(self):
        self.assertEqual(self.result([summary(),bank()])['status'],'PASS')
    def test_missing_video_or_native_bank_never_pass(self):
        for lines in ([],[summary()],[bank()]):self.assertEqual(self.result(lines)['status'],'INCOMPLETE')
    def test_late_single_frame_floor_error_fails(self):
        r=self.result([alert(frame=2500),summary(maxpx=12,badframes=1),bank()]);self.assertEqual(r['status'],'FAIL');self.assertEqual(len(r['alerts']),2)
    def test_missing_alert_is_not_a_clean_round(self):
        self.assertEqual(self.result([summary(maxpx=12,badframes=1),bank()])['status'],'FAIL')
    def test_unmeasured_floor_or_pending_resume_is_incomplete(self):
        for changes in ({'measured':100},{'pending_resume':1}):self.assertEqual(self.result([summary(**changes),bank()])['status'],'INCOMPLETE')
    def test_resume_outside_or_bad_a6(self):
        for k in ('badresume','outside','bada6'):self.assertEqual(self.result([summary(**{k:1}),bank()])['status'],'FAIL')
    def test_unsafe_or_unprotected_bank(self):
        for changes in ({'mask':255},{'sr':0x2200},{'new':5},{'old':4}):self.assertEqual(self.result([summary(),bank(**changes)])['status'],'FAIL')
    def test_bank4_classifier(self):
        game=qualify(TASK,one_match(stage=0x17));self.assertEqual(self.result([summary(stage=0x17,bank=4),bank(stage=0x17,old=4,new=4,classifier=0)],game=game)['status'],'FAIL')
    def test_malformed_duplicate_and_wrong_round(self):
        for lines in ([summary()+' maxpx=0',bank()],[summary(),summary(),bank()],[summary(round=2),bank()],[summary(active=599),bank()]):self.assertEqual(self.result(lines)['status'],'FAIL')
    def test_disagreeing_cadence(self):
        self.assertEqual(self.result([summary(zero=1),bank()])['status'],'FAIL')
    def test_cadence_without_native_updates_incomplete(self):
        self.assertEqual(self.result([summary(zero=599,one=0,max_zero_run=599,update_total=0),bank()])['status'],'INCOMPLETE')
    def test_no_assumption_that_zero_update_means_game_bug(self):
        r=self.result([summary(zero=3,one=596,max_zero_run=3,update_total=596),bank()]);self.assertEqual(r['status'],'PASS');self.assertEqual(r['rounds'][0]['max_zero_run'],3)
    def test_actual_lua_taps(self):
        script=Path(__file__).with_name('natural_video.lua').read_text();lua=LuaRuntime()
        for case,expected in (('clean','PASS'),('paired','PASS'),('late_bank','PASS'),('floor_late','FAIL'),('bad_resume','FAIL')):
            with self.subTest(case=case):
                lines=lua.run(script,case,HOST).splitlines();r=self.result(lines)
                self.assertEqual(r['status'],expected,str(r))
    def test_normal_cadence_no_dm_raster(self):
        task={**TASK,'mode':'normal'};game=qualify(task,one_match(task));zero={x:0 for x in ('acks','samples','measured','writes','maxpx','badframes','outside','bada6','resumes','badresume','maxcycles','unmeasured','pending_resume')}
        lines=[summary(stage=0,bank=0,**zero),summary(round=2,frame=3600,stage=0,bank=0,**zero)]
        self.assertEqual(self.result(lines,task,game)['status'],'PASS')
    def test_aggregate_unique_edges_and_no_false_qualification(self):
        good={'case':TASK,'status':'PASS','video':self.result([summary(),bank()])}
        incomplete={'case':TASK,'status':'INCOMPLETE','video':self.result([summary()])}
        fault={'case':TASK,'status':'FAIL','video':self.result([summary(),bank(mask=255)])}
        for cases,num in (([good,good,incomplete],1),([incomplete],0),([good,fault],0)):
            r=coverage(cases);row=next(x for x in r['native_dm_edges'] if x['profile']=='mvs' and x['speed']=='standard')
            self.assertEqual(row['qualified'],num);self.assertEqual(row['observed'],1)

    def test_production_runner_requires_video_gate(self):
        for extra,status in (([summary(),bank()],'PASS'),([alert(),summary(maxpx=12,badframes=1),bank()],'FAIL'),([], 'INCOMPLETE')):
            with self.subTest(status=status), TemporaryDirectory() as root:
                args=SimpleNamespace(mame=Path('/mame'),romset=Path('/roms'),bios_dir=Path('/bios'),frames=20000,timeout=60)
                def fake_run(cmd,**kwargs):
                    self.assertEqual(kwargs['env']['WHPR_NATURAL_VIDEO'],'1')
                    kwargs['stdout'].write(('\n'.join(one_match()+extra)+'\n').encode());return SimpleNamespace(returncode=0)
                with patch('test_natural_gameplay.subprocess.run',side_effect=fake_run):
                    r=run_case(TASK,args,Path(root))
                self.assertEqual(r['gameplay_status'],'PASS');self.assertEqual(r['status'],status)

    def test_partial_round_alert_is_retained(self):
        lines=fight(TASK)[:1]+[terminal(TASK,rounds=0,matches=0,status='INCOMPLETE',reason='frame_budget')]
        game=qualify(TASK,lines);r=self.result([alert()],game=game)
        self.assertEqual(r['status'],'FAIL');self.assertEqual(r['alerts'][0]['kind'],'floor_scanline')


if __name__=='__main__':unittest.main()

#!/usr/bin/env python3
"""Exercise the real foreground observer in a ROM-free Lua host.

These are synthetic VRAM observations, not MAME gameplay results.
"""

from pathlib import Path
import unittest

from test_modes import decor_metrics
from test_raster_probe import LuaRuntime


HOST = r'''
local first,last=2300,3320
local turbo=CASE=='late_water_turbo' or CASE=='turbo_clean' or CASE=='turbo_missing'
local env={GAME='whp',S='15',OUT='memory',TAG='decor_15',T=tostring(first),
  WHPR_DECOR_RASTER_DIR='memory',WHPR_RSLOW_PC='2f9000',WHPR_DECOR_SPEED=turbo and 'turbo' or 'standard'}
os.getenv=function(k) return env[k] end
io.open=function()
  return {write=function() end,close=function() end}
end
local output={}
print=function(s) output[#output+1]=s end
local frame,line,addr=first,16,0x8432
local pc={value=0x10ea80}
local words={}
local taps,schedule={},{}
local mem={}
function mem:read_u8(a)
  if a==0x105f80 then
    return ((turbo and CASE~='turbo_missing') or CASE=='standard_wrong_speed') and 0xa5 or 0
  end
  return ({[0x105f02]=2,[0x10b005]=0x15,[0x10b004]=2,[0x10c120]=0})[a] or 0
end
function mem:read_u16(a) return a==0x3c0006 and ((0x100+line)<<7) or 0 end
function mem:write_u8() end
function mem:install_write_tap(a,b,name,fn) taps[name]=fn; return fn end
local vram={read=function(_,a) return words[a] or 0 end}
local offset={read=function() return addr end}
local m={devices={[':spritegen']={items={['0/m_videoram']=vram,['0/m_vram_offset']=offset}}},
  screens={[':screen']={snapshot=function() end}},time={as_double=function() return frame/60+line/16000 end},
  exit=function() end}
emu={item=function(x) return x end}
local h={aes=false,mem=mem,cpu={state={CURPC=pc}},m=m,frame=function() return frame end,
  coin=function() end,start1=function() end,p1=function() end}
function h.at(f,fn) schedule[f]=schedule[f] or {}; table.insert(schedule[f],fn) end
assert(load(PROBE,'bgcheck.lua'))()(h)

local function write(a,data)
  addr=a; taps.bg(0,data,0xffff); words[a]=data
end
for f=first,last+1 do
  frame=f
  if f<=last then
    pc.value=0x10ea80; line=120; write(0x8432,20<<7)
  end
  if f==2443 then
    local oldx,newx=29,37
    line=CASE=='blanking' and 15 or 16
    pc.value=0x2f83d4
    if CASE=='offscreen' then oldx,newx=350,360 end
    if CASE=='wrap' then oldx,newx=500,510 end
    if CASE=='late_water_turbo' or CASE=='blanking' or CASE=='offscreen' or CASE=='wrap' then
      words[0x8200+300]=12 -- unchained 12-tile column, top at zero
      words[0x8000+300]=0x0f00 -- 16-pixel column width
      words[0x8400+300]=oldx<<7
      write(0x8400+300,newx<<7)
    end
  end
  for _,fn in ipairs(schedule[f] or {}) do fn() end
end
AUDIT_OUTPUT=table.concat(output,'\n')
'''


class DecorProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.probe = Path(__file__).with_name("bgcheck.lua").read_text(encoding="utf-8")
        cls.lua = LuaRuntime()

    def check(self, case, speed, verdict, foreground=0, offscreen=0, speed_frames=1021):
        lines = self.lua.run(self.probe, case, host=HOST).splitlines()
        self.assertIn(f"WHPR_RESULT decor_15 {verdict}", lines)
        metrics = decor_metrics("decor_15", lines, speed)
        self.assertIsNotNone(metrics, lines)
        self.assertEqual(metrics["active"], 1021)
        self.assertEqual(metrics["speed_frames"], speed_frames)
        self.assertEqual(metrics["foreground"], foreground)
        self.assertEqual(metrics["offscreen"], offscreen)

    def test_water_visible_write_at_line_16(self):
        self.check("late_water_turbo", "turbo", "FAIL", foreground=1)

    def test_same_write_in_blanking_is_allowed(self):
        self.check("blanking", "standard", "PASS")

    def test_offscreen_chain_is_not_a_visible_failure(self):
        self.check("offscreen", "standard", "PASS", offscreen=1)

    def test_chain_near_x_wrap_is_not_silently_excluded(self):
        self.check("wrap", "standard", "FAIL", foreground=1)

    def test_turbo_and_standard_are_measured_not_assumed(self):
        self.check("turbo_clean", "turbo", "PASS")
        self.check("turbo_missing", "turbo", "FAIL", speed_frames=0)
        self.check("standard_wrong_speed", "standard", "FAIL", speed_frames=0)


if __name__ == "__main__":
    unittest.main()

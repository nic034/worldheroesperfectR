#!/usr/bin/env python3
"""Exercise the actual Continue driver with an in-memory Lua host, without ROMs.

This verifies the driver's ordered coverage gate and inputs. It does not prove
that WHPR reaches these states; real-game execution must be reported separately.
Requires liblua5.4, as does test_raster_probe.py.
"""

from pathlib import Path
import unittest

from test_raster_probe import LuaRuntime


SOURCE = Path(__file__).with_name("hardware_continue.lua").read_text(encoding="utf-8")
HOST = r'''
local frame, output, taps, callbacks, scheduled, stopped = 0, {}, {}, {}, {}, false
local p2_rights, p2_locked_normal, host_phase = 0, false, 'boot'
local bytes = {[0x10b408]=0}
local state = {CURPC={value=0},SR={value=0x2000}}
local env = {
  WHPR_HW_CASE=(CASE=='complete_versus' or CASE=='delayed_p2' or CASE=='missing_p2'
    or CASE=='pending_character_a' or CASE=='versus_missing_prompt')
    and 'continue_versus' or 'continue_solo',
  WHPR_HW_CONTINUE_LIMIT_F='2500'
}
if CASE=='complete_with_capture' or CASE=='selector_closes_before_capture' then
  env.WHPR_HW_CAPTURE_DIR='captures'
end
os.getenv=function(k) return env[k] end
print=function(...)
  local a={...};for i,v in ipairs(a) do a[i]=tostring(v) end
  output[#output+1]=table.concat(a,' ')
end
local mem={}
function mem:read_u8(a) return bytes[a] or 0 end
function mem:read_u16(a) return a==0x400002 and 0x7fff or 0 end
function mem:write_u8(a,v) bytes[a]=v;print(string.format('WRITE8 %x %x',a,v)) end
function mem:write_u32(a,v) print(string.format('WRITE32 %x %x',a,v)) end
function mem:install_write_tap(a,b,name,fn) taps[name]=fn;return fn end
local h={mem=mem,cpu={state=state},aes=true}
function h.on_continue_phase(next_phase) host_phase=next_phase end
function h.frame() return frame end
function h.at(f,fn) scheduled[#scheduled+1]={f=f,fn=fn} end
function h.start1(f) print('START1',f,'requested_at',frame) end
function h.start2(f) print('START2',f,'requested_at',frame) end
function h.coin(f) print('COIN',f) end
function h.p1(f,name)
  print('P1',name,f)
  if name=='Right' then
    h.at(f+1,function() bytes[0x10c555]=(bytes[0x10c555] or 0) | 1 end)
  end
end
function h.p2(f,name)
  print('P2',name,f)
  if name=='Right' then
    p2_rights=p2_rights+1
    if CASE~='missing_p2' and (CASE~='delayed_p2' or p2_rights>=2) then
      h.at(f+1,function()
        if not p2_locked_normal then bytes[0x10c555]=(bytes[0x10c555] or 0) | 2 end
      end)
    end
  elseif name=='A' then
    h.at(f+1,function()
      if (host_phase=='mode_first' or host_phase=='mode_return') and (bytes[0x10c555] or 0) & 2 == 0 then
        p2_locked_normal=true
      end
    end)
  end
end
local vram_values={[0x8201]=1,[0x8202]=0x40,[0x40]=0x1234,[0x41]=0x2500,[0x80]=0x5678,[0x81]=0x3400}
local continue_letters={0x7543,0x754f,0x754e,0x7554,0x7549,0x754e,0x7555,0x7545}
local vram={read=function(_,a) return vram_values[a] or 0 end}
local shadow={read=function() return 1 end}
local palette_bank={read=function() return 0x1000 end}
h.m={exit=function() stopped=true end,
  devices={[':spritegen']={items={['0/m_videoram']=vram}},
    [':']={items={['0/m_palette_bank']=palette_bank,['0/m_screen_shadow']=shadow}}},
  screens={[':screen']={snapshot=function(_,p) print('SNAPSHOT',p) end}}}
io.open=function()
  return {write=function(_, text)
    if text:match('^SCB1 ') or text:match('^frame=') or text:match('^PAL 0001 ') then print(text:sub(1,-2)) end
    return true
  end,close=function() return true end}
end
local stop_callback
emu={
  item=function(item) return item end,
  register_frame_done=function(fn) callbacks[#callbacks+1]=fn end,
  add_machine_stop_notifier=function(fn) stop_callback=fn;return fn end,
}
assert(load(PROBE,'hardware_continue.lua'))()(h)
local function cursor()
  state.CURPC.value=0x1d732
  taps.hardware_continue_cursor(0x10b076,0x027f,0xffff)
end
local function mode()
  bytes[0x10c555]=0;p2_rights=0;p2_locked_normal=false
  state.CURPC.value=0x24220a
  taps.hardware_continue_mode(0x10e204,0,0xff00)
end
local function bank(value)
  state.CURPC.value=0x4d780
  taps.hardware_continue_bank(0x2ffff0,value,0xffff)
end
local function fight()
  bytes[0x10b004]=2;bytes[0x105f02]=4;bytes[0x105f00]=1
  bytes[0x10c120]=0;bytes[0x10600c]=128
end
local return_path=CASE~='missing_continue' and CASE~='interrupted_first_fight'
for f=0,2500 do
  frame=f
  if f==550 then
    bytes[0x10b408]=(CASE=='complete_versus' or CASE=='delayed_p2' or CASE=='missing_p2'
      or CASE=='pending_character_a' or CASE=='versus_missing_prompt') and 3 or 1
  end
  for _,e in ipairs(scheduled) do if e.f==f then e.fn() end end
  if f==600 then cursor() end
  if f==699 and CASE~='pending_character_a' then bank(1) end
  if f==614 and CASE=='pending_character_a' then bank(1) end
  if f==615 and CASE=='pending_character_a' then mode() end
  if f==700 then
    if CASE=='wrong_players' then bytes[0x10b408]=3 end
    if CASE~='pending_character_a' then mode() end
  end
  if f==840 and CASE~='delayed_p2' and CASE~='missing_p2' then bank(0) end
  if f==850 and CASE~='delayed_p2' and CASE~='missing_p2' then fight() end
  if f==900 and CASE=='delayed_p2' then bank(0) end
  if f==910 and CASE=='delayed_p2' then fight() end
  if f==1100 and return_path then
    if CASE=='complete_versus' or CASE=='delayed_p2' or CASE=='pending_character_a'
      or CASE=='versus_missing_prompt' then
      bytes[0x10b004]=1;bytes[0x10b408]=2
      if CASE~='versus_missing_prompt' then
        for i,tile in ipairs(continue_letters) do vram_values[0x70e3+(i-1)*0x20]=tile end
      end
    else
      bytes[0x10b004]=9
    end
  end
  if f==1180 and (CASE=='complete_versus' or CASE=='delayed_p2' or CASE=='pending_character_a') then
    bytes[0x10b408]=3
  end
  if f==1200 and return_path and CASE~='missing_return_cursor' and CASE~='versus_missing_prompt' then cursor() end
  if f==1299 and return_path and CASE~='versus_missing_prompt' then bank(1) end
  if f==1300 and return_path and CASE~='missing_return_mode' and CASE~='versus_missing_prompt' then mode() end
  if f==1375 and CASE=='selector_closes_before_capture' then bank(0) end
  if f==1440 and CASE~='missing_selector_exit' and CASE~='delayed_p2' then bank(0) end
  if f==1450 and return_path and CASE~='missing_second_fight' and CASE~='delayed_p2' then fight() end
  if f==1500 and CASE=='delayed_p2' then bank(0) end
  if f==1510 and CASE=='delayed_p2' then fight() end
  if CASE=='interrupted_first_fight' and f>=850 then
    bytes[0x10c120]=(f%2==0) and 1 or 0
  end
  if CASE=='interrupted_second_fight' and f>=1450 then
    bytes[0x10c120]=(f%60==0) and 1 or 0
  end
  for _,fn in ipairs(callbacks) do fn() end
  if stopped then break end
end
if stop_callback then stop_callback() end
AUDIT_OUTPUT=table.concat(output,'\n')
'''


def run_case(runtime, case):
    # Run an independent host with the same liblua binding as the raster tests.
    source = ("local CASE='" + case + "'\nlocal PROBE=[====[" + SOURCE
              + "]====]\n" + HOST).encode("utf-8")
    lib = runtime.lib
    state = lib.luaL_newstate()
    if not state:
        raise MemoryError("Could not create Lua state")
    try:
        lib.luaL_openlibs(state)
        status = lib.luaL_loadbufferx(state, source, len(source), b"continue-test", None)
        if not status:
            status = lib.lua_pcallk(state, 0, 0, 0, 0, None)
        if status:
            raise RuntimeError(lib.lua_tolstring(state, -1, None).decode("utf-8"))
        lib.lua_getglobal(state, b"AUDIT_OUTPUT")
        return lib.lua_tolstring(state, -1, None).decode("utf-8")
    finally:
        lib.lua_close(state)


class ContinueScenarioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = LuaRuntime()

    def test_complete_ordered_solo_route(self):
        output = run_case(self.runtime, "complete_solo")
        self.assertIn("WHPR_RESULT continue_solo PASS", output)
        self.assertEqual(output.count("WHPR_RESULT "), 1)
        self.assertIn("second_fight_frames=120", output)
        self.assertIn("event=continue frame=1100", output)
        self.assertIn("START1 1150 requested_at 1130", output)
        self.assertEqual(output.count("WRITE8 "), 3)
        self.assertEqual(output.count("WRITE32 "), 1)

    def test_complete_ordered_versus_route(self):
        output = run_case(self.runtime, "complete_versus")
        self.assertIn("WHPR_RESULT continue_versus PASS", output)
        self.assertIn("event=continue frame=1100", output)
        self.assertIn("players=2", output)
        self.assertIn("START2 560 requested_at 500", output)
        self.assertIn("P2 Right 1360", output)
        self.assertNotIn("START2 1150", output)
        self.assertIn("choices=03 requested=03", output)

    def test_late_second_player_cursor_retries_only_that_player(self):
        output = run_case(self.runtime, "delayed_p2")
        self.assertIn("WHPR_RESULT continue_versus PASS", output)
        self.assertIn("index=1 attempt=1 frame=812 choices=01 requested=03", output)
        self.assertIn("index=1 attempt=2 frame=847 choices=03 requested=03", output)
        self.assertIn("index=2 attempt=2 frame=1447 choices=03 requested=03", output)
        self.assertIn("P2 Right 817", output)
        self.assertNotIn("P1 Right 817", output)
        self.assertIn("P2 A 860", output)

    def test_missing_second_player_cursor_fails_without_mode_confirmation(self):
        output = run_case(self.runtime, "missing_p2")
        self.assertIn("WHPR_RESULT continue_versus FAIL", output)
        self.assertIn("index=1 attempt=5 frame=952 choices=01 requested=03", output)
        self.assertIn("Death Match cursor not reached for every active player", output)
        self.assertNotIn("P1 A 815", output)
        self.assertNotIn("P2 A 825", output)
        self.assertNotIn("event=fight_first", output)

    def test_pending_character_confirmation_cannot_lock_j2_on_normal(self):
        output = run_case(self.runtime, "pending_character_a")
        self.assertIn("WHPR_RESULT continue_versus PASS", output)
        self.assertIn("event=mode_first frame=615", output)
        self.assertNotIn("P2 A 625", output)
        self.assertIn("choices=03 requested=03", output)

    def test_versus_player_drop_without_continue_text_does_not_pass(self):
        output = run_case(self.runtime, "versus_missing_prompt")
        self.assertIn("WHPR_RESULT continue_versus FAIL", output)
        self.assertIn("frame deadline in wait_continue", output)
        self.assertNotIn("event=continue", output)
        self.assertNotIn("START1 1150", output)

    def test_capture_records_palette_latches_and_linked_sprite_rows(self):
        output = run_case(self.runtime, "complete_with_capture")
        self.assertIn("WHPR_RESULT continue_solo PASS", output)
        self.assertIn("frame=1380 DMACT=4 RASOK=0 phase=9 stage=00 palette_base=4096 shadow=1", output)
        self.assertIn("PAL 0001 7fff", output)
        self.assertIn("SCB1 001 00 1234 2500", output)
        self.assertIn("SCB1 002 00 5678 3400", output)
        self.assertIn("event=capture_player-before-continue frame=690", output)
        self.assertIn("event=capture_player-after-continue frame=1290", output)
        self.assertEqual(output.count("SNAPSHOT "), 5)

    def test_closed_selector_is_not_captured_as_the_return_menu(self):
        output = run_case(self.runtime, "selector_closes_before_capture")
        self.assertIn("event=mode_exit frame=1375", output)
        self.assertNotIn("capture_mode-after-continue", output)

    def test_missing_continue_never_passes_or_sends_continue_start(self):
        output = run_case(self.runtime, "missing_continue")
        self.assertIn("WHPR_RESULT continue_solo FAIL", output)
        self.assertNotIn("requested_at 1130", output)
        self.assertIn("frame deadline in wait_continue", output)

    def test_return_mode_cannot_replace_return_character_event(self):
        output = run_case(self.runtime, "missing_return_cursor")
        self.assertIn("WHPR_RESULT continue_solo FAIL", output)
        self.assertIn("mode entry without the required character-selection event", output)

    def test_return_character_event_cannot_replace_return_mode(self):
        output = run_case(self.runtime, "missing_return_mode")
        self.assertIn("WHPR_RESULT continue_solo FAIL", output)
        self.assertIn("frame deadline in characters_return", output)

    def test_return_mode_requires_real_second_fight(self):
        output = run_case(self.runtime, "missing_second_fight")
        self.assertIn("WHPR_RESULT continue_solo FAIL", output)
        self.assertIn("frame deadline in mode_return", output)

    def test_wrong_player_count_fails(self):
        output = run_case(self.runtime, "wrong_players")
        self.assertIn("WHPR_RESULT continue_solo FAIL", output)
        self.assertIn("wrong player count at mode entry", output)

    def test_second_fight_requires_consecutive_frames(self):
        output = run_case(self.runtime, "interrupted_second_fight")
        self.assertIn("WHPR_RESULT continue_solo FAIL", output)
        self.assertIn("frame deadline in fight_return", output)

    def test_first_fight_requires_consecutive_frames_before_forcing_loss(self):
        output = run_case(self.runtime, "interrupted_first_fight")
        self.assertIn("WHPR_RESULT continue_solo FAIL", output)
        self.assertIn("frame deadline in fight_first", output)
        self.assertIn("accelerated=false", output)
        self.assertNotIn("WRITE8 ", output)
        self.assertNotIn("WRITE32 ", output)

    def test_stale_fight_variables_cannot_replace_selector_exit(self):
        output = run_case(self.runtime, "missing_selector_exit")
        self.assertIn("WHPR_RESULT continue_solo FAIL", output)
        self.assertIn("frame deadline in mode_return", output)


if __name__ == "__main__":
    unittest.main()

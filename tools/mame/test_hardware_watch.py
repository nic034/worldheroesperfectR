#!/usr/bin/env python3
"""Run the actual hardware observer in a ROM-free Lua host with injected faults.

The host supplies bus transfers and MAME callbacks; it does not emulate a CPU
or hardware. These tests qualify the observer and evidence gate. The separate
hardware_bench selftest executes diagnostic code in MAME.
"""

import json
from pathlib import Path
import re
import tempfile
import unittest

import hardware_bench as bench
from test_raster_probe import LuaRuntime


SOURCE = Path(__file__).with_name("hardware_watch.lua").read_text(encoding="utf-8")
BANK_SOURCE = Path(__file__).with_name("hardware_banks.lua").read_text(encoding="utf-8")
HOST = r'''
local frame, output, logs, scheduled, frame_callbacks = 0, {}, {}, {}, {}
local taps, reset_callback, stop_callback, mapping_callback = {}, nil, nil, nil
local removed, reinstalled, unsubscribed, non_nil = 0, 0, 0, 0
local fail_memory, closing, beam_v, beam_h = false, false, 0, 0
local bytes = {}
local selected_bank = 0
local state = {CURPC={value=0x10e080},SR={value=0x2700}}
local env = {
  WHPR_HW_TRACE='memory-trace',WHPR_HW_SESSION='fresh-session',
  WHPR_HW_CASE=CASE,WHPR_HW_PROFILE='aes:unibios40',WHPR_HW_ARM_FRAME='500',
  WHPR_HW_PROGRAM='memory-program'
}
os.getenv=function(k) return env[k] end
print=function(...)
  local a={...};for i,v in ipairs(a) do a[i]=tostring(v) end
  logs[#logs+1]=table.concat(a,' ')
end
local stream={}
function stream:write(...)
  if CASE=='io_write' and frame>=550 then return nil,'injected write failure' end
  local a={...};for i,v in ipairs(a) do a[i]=tostring(v) end
  output[#output+1]=table.concat(a)
  return self
end
function stream:flush()
  if CASE=='io_flush' and frame>=550 or CASE=='io_final_flush' and closing then
    return nil,'injected flush failure'
  end
  return true
end
function stream:close()
  if CASE=='io_close' then return nil,'injected close failure' end
  return true
end
io.open=function(path,mode)
  if path=='memory-program' and mode=='rb' then
    local parts={}
    for bank=0,7 do parts[#parts+1]=string.rep(string.pack('<I2',0xb000+bank),0x80000) end
    local program=table.concat(parts)
    return {read=function(_,n) return program:sub(1,n) end,close=function() return true end}
  end
  if CASE=='io_open' then return nil,'injected open failure' end
  return stream
end
local function subscription(fn)
  return {unsubscribe=function() unsubscribed=unsubscribed+1 end}
end
local mem={}
function mem:read_u16(a)
  if fail_memory then error('injected memory accessor failure') end
  if a>=0x200000 and a<=0x2fffff then return 0xb001+selected_bank end
  return 0xb000
end
function mem:read_u8(a)
  if fail_memory then error('injected memory accessor failure') end
  return bytes[a] or 0
end
function mem:add_change_notifier(fn)
  mapping_callback=fn
  return subscription(fn)
end
function mem:install_write_tap(a,b,name,fn)
  local t={first=a,last=b,name=name,fn=fn,active=true}
  function t:remove() self.active=false;removed=removed+1 end
  function t:reinstall() self.active=true;reinstalled=reinstalled+1 end
  taps[#taps+1]=t
  return t
end
local pixel=1/6000000
local screen={width=384,height=264,pixel_period=pixel,
  scan_period=384*pixel,frame_period=384*264*pixel}
function screen:time_until_pos(v,h)
  assert(v==0 and h==0)
  return self.frame_period-(beam_v*384+beam_h)*pixel
end
local h={mem=mem,cpu={state=state},aes=true}
function h.frame() return frame end
function h.at(f,fn) scheduled[#scheduled+1]={f=f,fn=fn} end
h.m={system={name='aes'},screens={[':screen']=screen},
  time={as_double=function() return frame/60 end}}
emu={
  app_version=function() return '0.276' end,
  register_frame_done=function(fn) frame_callbacks[#frame_callbacks+1]=fn end,
  add_machine_stop_notifier=function(fn) stop_callback=fn;return subscription(fn) end,
  add_machine_reset_notifier=function(fn) reset_callback=fn;return subscription(fn) end,
}
local function bus(addr,data,mask)
  for _,tap in ipairs(taps) do
    if tap.active and addr>=tap.first and addr<=tap.last then
      if tap.fn(addr,data,mask)~=nil then non_nil=non_nil+1 end
    end
  end
  if addr>=0x2ffff0 and addr<=0x2fffff then
    selected_bank=data & 7
    if selected_bank==7 then selected_bank=0 end
  end
end
dofile=function(path)
  assert(path:match('hardware_banks.lua$'),'unexpected module '..path)
  return assert(load(BANK_PROBE,'hardware_banks.lua'))()
end
local installed,problem=pcall(function() assert(load(PROBE,'hardware_watch.lua'))()(h) end)
if not installed then print('[LUA ERROR] '..tostring(problem)) end
if CASE=='duplicate_install' then
  local ok,why=pcall(function() assert(load(PROBE,'hardware_watch.lua'))()(h) end)
  assert(not ok and tostring(why):find('hardware observer already installed',1,true))
  print('DUPLICATE_INSTALL_REJECTED')
end
local last=CASE=='short' and 550 or CASE=='overflow' and 601100 or 620
local step=CASE=='overflow' and 60 or 1
if installed then
  frame=499
  if CASE=='reset_before_arm' then reset_callback() end
  for f=500,last,step do
    frame=f
    for _,e in ipairs(scheduled) do if e.f==f then e.fn() end end
    if f==500 then
      bus(0x2ffff0,0,0xffff)
      bus(0x3c0002,0x1234,0xffff)
      bus(0x300000,0,0x00ff)
    else
      local kick=CASE~='watchdog_gap' and CASE~='watchdog_reads'
      if kick then
        if CASE=='watchdog_high_lane' then bus(0x300000,0,0xff00)
        elseif CASE=='watchdog_word' then bus(0x300000,0,0xffff)
        elseif CASE=='watchdog_mirror' then bus(0x31fffe,0,0x00ff)
        else bus(0x300000,0,0x00ff) end
      elseif CASE=='watchdog_reads' then mem:read_u8(0x300001) end
    end
    if f==520 then
      if CASE=='port_alias' then bus(0x2fffe0,2,0xffff)
      elseif CASE=='bank_byte' then bus(0x2ffff0,0x0202,0x00ff)
      elseif CASE=='bank_high_byte' then bus(0x2ffff0,0x0202,0xff00)
      elseif CASE=='bank_range' then bus(0x2ffff0,7,0xffff)
      elseif CASE=='bank_irq' or CASE=='bank_irq_masked' then
        bytes[0x105f02],bytes[0x105f0d]=2,1
        state.SR.value=CASE=='bank_irq' and 0x2000 or 0x2200
        bus(0x2ffff0,1,0xffff)
        bytes[0x105f02],bytes[0x105f0d],state.SR.value=0,0,0x2700
      elseif CASE=='vram_byte' then bus(0x3c0002,0x1212,0xff00)
      elseif CASE=='vram_low_byte' then bus(0x3c0002,0x1212,0x00ff)
      elseif CASE=='vram_mirror' then bus(0x3c0102,0x1234,0xffff)
      elseif CASE=='suppression' then
        for i=1,25 do bus(0x2ffff0,7,0xffff) end
      elseif CASE=='observer_throw' then
        fail_memory=true;bus(0x2ffff0,1,0xffff);fail_memory=false
      elseif CASE=='mapping_write' then mapping_callback('w')
      elseif CASE=='mapping_read' then mapping_callback('r')
      elseif CASE=='mapping_storm' then
        for i=1,25 do mapping_callback(i%2==0 and 'r' or 'rw') end
      elseif CASE=='reset' then reset_callback()
      elseif CASE=='palette_active' then
        beam_v,beam_h=100,100;bus(0x400002,0x1234,0xffff);beam_v,beam_h=0,0
      elseif CASE=='palette_blank' then bus(0x400002,0x1234,0xffff)
      end
    end
    if CASE~='no_frame_callbacks' and (CASE~='missing_frame_callback' or f~=550) then
      for _,fn in ipairs(frame_callbacks) do fn() end
      if CASE=='duplicate_frame_callback' then for _,fn in ipairs(frame_callbacks) do fn() end end
    end
  end
  frame=frame+1
  closing=true
  if CASE~='missing_stop' and stop_callback then
    stop_callback()
    if CASE=='duplicate_stop' then stop_callback() end
  end
end
AUDIT_OUTPUT=table.concat(output)
AUDIT_LOG=table.concat(logs,'\n')
AUDIT_HOST=string.format('non_nil=%d removed=%d reinstalled=%d unsubscribed=%d',
  non_nil,removed,reinstalled,unsubscribed)
'''


def execute_host(runtime, case):
    if not re.fullmatch(r"[a-z_]+", case):
        raise ValueError("Invalid host case")
    separator = "===="
    while "]" + separator + "]" in SOURCE:
        separator += "="
    source = ("local CASE='" + case + "'\nlocal PROBE=[" + separator + "[" + SOURCE
              + "]" + separator + "]\nlocal BANK_PROBE=[" + separator + "[" + BANK_SOURCE
              + "]" + separator + "]\n" + HOST).encode("utf-8")
    lib = runtime.lib
    state = lib.luaL_newstate()
    if not state:
        raise MemoryError("Could not create Lua state")
    try:
        lib.luaL_openlibs(state)
        status = lib.luaL_loadbufferx(state, source, len(source), b"hardware-watch-test", None)
        if not status:
            status = lib.lua_pcallk(state, 0, 0, 0, 0, None)
        if status:
            raise RuntimeError(lib.lua_tolstring(state, -1, None).decode("utf-8"))
        output = []
        for variable in (b"AUDIT_OUTPUT", b"AUDIT_LOG", b"AUDIT_HOST"):
            lib.lua_getglobal(state, variable)
            value = lib.lua_tolstring(state, -1, None)
            if value is None:
                raise RuntimeError("The Lua host did not produce " + variable.decode("ascii"))
            output.append(value.decode("utf-8"))
        return tuple(output)
    finally:
        lib.lua_close(state)


class HardwareObserverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = LuaRuntime()

    def run_case(self, case):
        raw, log, host = execute_host(self.runtime, case)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trace.jsonl"
            path.write_text(raw, encoding="utf-8")
            result = bench.validate_trace(
                path, session="fresh-session", case=case, profile="aes:unibios40",
                runtime_error="observer runtime error" if bench.RUNTIME_ERROR.search(log) else None,
                require_exceptions=False,  # This host exercises bus/bank sensors; native hooks have their own tests.
            )
        rows = [json.loads(line) for line in raw.splitlines()]
        metrics = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", host)}
        self.assertEqual(metrics["non_nil"], 0, "A read-only tap returned replacement bus data")
        return result, rows, log, metrics

    def test_baseline_measures_real_distinct_callback_frames(self):
        result, rows, _, host = self.run_case("baseline")
        self.assertEqual(result["status"], "PASS", result)
        self.assertEqual(result["armed_frames"], 121)
        self.assertEqual(rows[-1]["last_observed_frame"], 620)
        self.assertEqual(rows[-1]["frame"], 621)
        self.assertEqual(host["removed"], 5)
        self.assertEqual(host["unsubscribed"], 2)

    def test_each_fault_is_detected_by_the_actual_lua(self):
        cases = {
            "port_alias": "BANK_PORT_ALIAS", "bank_byte": "BANK_BYTE",
            "bank_range": "BANK_RANGE", "bank_irq": "BANK_IRQ_ACTIVE",
            "vram_byte": "VRAM_BYTE", "watchdog_gap": "WATCHDOG_GAP",
            "reset": "UNEXPECTED_RESET",
        }
        for case, code in cases.items():
            with self.subTest(case=case):
                result, _, _, _ = self.run_case(case)
                self.assertEqual(result["status"], "FAIL", result)
                self.assertEqual(result["violations"], [code])

    def test_masked_dm_bank_change_does_not_raise_irq_hazard(self):
        result, _, _, _ = self.run_case("bank_irq_masked")
        self.assertEqual(result["status"], "PASS", result)

    def test_high_byte_bank_value_is_normalized_before_range_check(self):
        result, rows, _, _ = self.run_case("bank_high_byte")
        self.assertEqual(result["violations"], ["BANK_BYTE"])
        event = next(row for row in rows if row.get("code") == "BANK_BYTE")
        self.assertEqual(event["value"], 2)
        self.assertEqual(event["address"], 0x2FFFF0)

    def test_low_byte_bank_address_and_value_are_normalized(self):
        result, rows, _, _ = self.run_case("bank_byte")
        self.assertEqual(result["violations"], ["BANK_BYTE"])
        event = next(row for row in rows if row.get("code") == "BANK_BYTE")
        self.assertEqual(event["value"], 2)
        self.assertEqual(event["address"], 0x2FFFF1)

    def test_watchdog_word_and_mirrored_low_lane_kick(self):
        for case in ("watchdog_word", "watchdog_mirror"):
            with self.subTest(case=case):
                result, _, _, _ = self.run_case(case)
                self.assertEqual(result["status"], "PASS", result)
                self.assertEqual(result["counts"]["watchdog_kicks"], 121)

    def test_watchdog_high_lane_and_reads_never_reload(self):
        for case in ("watchdog_high_lane", "watchdog_reads"):
            with self.subTest(case=case):
                result, _, _, _ = self.run_case(case)
                self.assertEqual(result["status"], "FAIL", result)
                self.assertEqual(result["violations"], ["WATCHDOG_GAP"])
                self.assertEqual(result["counts"]["watchdog_kicks"], 1)

    def test_low_byte_video_access_is_detected_even_if_mame_ignores_it(self):
        result, _, _, _ = self.run_case("vram_low_byte")
        self.assertEqual(result["violations"], ["VRAM_BYTE"])

    def test_video_mirror_is_review_not_proven_hardware_failure(self):
        result, rows, _, _ = self.run_case("vram_mirror")
        self.assertEqual(result["status"], "REVIEW", result)
        self.assertEqual(result["review"], ["VRAM_MIRROR"])
        event = next(row for row in rows if row.get("code") == "VRAM_MIRROR")
        self.assertEqual(event["register"], 0x3C0002)
        self.assertEqual(result["counts"]["vram_data_writes"], 2)

    def test_palette_active_raster_is_indicative_only(self):
        result, rows, _, _ = self.run_case("palette_active")
        self.assertEqual(result["status"], "REVIEW", result)
        event = next(row for row in rows if row.get("code") == "PALETTE_ACTIVE_ACCESS")
        self.assertEqual((event["vpos"], event["hpos"]), (100, 100))
        blank, _, _, _ = self.run_case("palette_blank")
        self.assertEqual(blank["status"], "PASS", blank)

    def test_missing_frame_callback_cannot_be_a_pass(self):
        result, _, _, _ = self.run_case("missing_frame_callback")
        self.assertEqual(result["status"], "INCOMPLETE", result)
        self.assertIn("TAP_GAP", result["event_counts"])

    def test_duplicate_callbacks_do_not_manufacture_frame_coverage(self):
        result, _, _, _ = self.run_case("duplicate_frame_callback")
        self.assertEqual(result["status"], "PASS", result)
        self.assertEqual(result["armed_frames"], 121)

    def test_no_frame_callbacks_or_stop_callback_cannot_pass(self):
        for case in ("no_frame_callbacks", "missing_stop"):
            with self.subTest(case=case):
                result, _, _, _ = self.run_case(case)
                self.assertEqual(result["status"], "INCOMPLETE", result)

    def test_duplicate_install_and_stop_are_guarded(self):
        result, _, log, _ = self.run_case("duplicate_install")
        self.assertEqual(result["status"], "PASS", result)
        self.assertIn("DUPLICATE_INSTALL_REJECTED", log)
        result, rows, _, _ = self.run_case("duplicate_stop")
        self.assertEqual(result["status"], "PASS", result)
        self.assertEqual(sum(row["kind"] == "footer" for row in rows), 1)

    def test_write_mapping_change_is_incomplete_despite_reinstallation(self):
        result, _, _, host = self.run_case("mapping_write")
        self.assertEqual(result["status"], "INCOMPLETE", result)
        self.assertIn("TAP_GAP", result["event_counts"])
        self.assertEqual(host["reinstalled"], 5)
        result, _, _, host = self.run_case("mapping_read")
        self.assertEqual(result["status"], "INCOMPLETE", result)
        self.assertEqual(result["events"][0]["reason"], "read_mapping_changed")
        self.assertGreater(result["counts"]["bank_window_paused_frames"], 0)
        self.assertEqual(host["reinstalled"], 0)

    def test_guarded_accessor_exception_is_visible_and_incomplete(self):
        result, _, log, _ = self.run_case("observer_throw")
        self.assertEqual(result["status"], "INCOMPLETE", result)
        self.assertIn("OBSERVER_ERROR", result["event_counts"])
        self.assertIn("HARDWARE_OBSERVER_ERROR", log)

    def test_mapping_storm_preserves_all_25_reset_mapping_details(self):
        result, rows, _, _ = self.run_case("mapping_storm")
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertEqual(result["event_counts"]["TAP_GAP"], 25)
        self.assertEqual(sum(row.get("code") == "TAP_GAP" for row in rows), 25)
        self.assertEqual(rows[-1]["details_suppressed"], 0)

    def test_reset_before_observation_is_separate_from_unexpected_reset(self):
        result, _, _, _ = self.run_case("reset_before_arm")
        self.assertEqual(result["status"], "PASS", result)
        self.assertEqual(result["counts"]["resets"], 0)
        self.assertNotIn("UNEXPECTED_RESET", result["event_counts"])

    def test_suppressed_details_keep_all_fault_counts(self):
        result, rows, _, _ = self.run_case("suppression")
        self.assertEqual(result["status"], "FAIL", result)
        self.assertEqual(result["event_counts"]["BANK_RANGE"], 25)
        self.assertEqual(sum(row.get("code") == "BANK_RANGE" for row in rows), 16)
        self.assertEqual(rows[-1]["details_suppressed"], 9)

    def test_bounded_trace_overflow_is_explicit_and_never_passes(self):
        result, rows, _, _ = self.run_case("overflow")
        self.assertEqual(result["status"], "INCOMPLETE", result)
        self.assertTrue(rows[-1]["overflow"])
        self.assertIn("TRACE_OVERFLOW", result["event_counts"])
        self.assertLessEqual(len(rows), 10000)

    def test_short_observation_does_not_become_pass(self):
        result, _, _, _ = self.run_case("short")
        self.assertEqual(result["status"], "NOT_OBSERVED", result)

    def test_open_write_and_midrun_flush_errors_are_incomplete(self):
        for case in ("io_open", "io_write", "io_flush"):
            with self.subTest(case=case):
                result, _, log, _ = self.run_case(case)
                self.assertEqual(result["status"], "INCOMPLETE", result)
                self.assertTrue(log)

    def test_final_flush_and_close_failures_override_complete_footer(self):
        for case in ("io_final_flush", "io_close"):
            with self.subTest(case=case):
                result, rows, log, _ = self.run_case(case)
                self.assertEqual(rows[-1]["kind"], "footer")
                self.assertIn("HARDWARE_OBSERVER_ERROR", log)
                self.assertEqual(result["status"], "INCOMPLETE", result)


if __name__ == "__main__":
    unittest.main()

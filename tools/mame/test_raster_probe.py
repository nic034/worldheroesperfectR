#!/usr/bin/env python3
"""Run the actual raster Lua probe against a ROM-free in-memory host.

This checks probe coverage and failure reporting, not emulated game behavior.
No ROM, log or report file is written. Python uses the system liblua5.4 through
ctypes; an unavailable library is an explicit test error, never a skipped pass.

Run from any directory:
    python tools/mame/test_raster_probe.py -v
    python tools/mame/test_raster_probe.py --source /path/to/older-probe.lua -v

The second command uses the same regression assertions on an older probe and
must fail if that probe accepts insufficient frame coverage.
"""

import argparse
import ctypes
import ctypes.util
from pathlib import Path
import re
import unittest


PROBE_SOURCE = Path(__file__).with_name("raster_detail.lua")

# The host supplies only APIs used by the probe. Samples remain in RAM; the
# intercepted output streams intentionally do not touch the real filesystem.
HOST = r'''
local stage = ({paired_water=0x15, paired_saw=0x16, paired_second_row=0x18, paired_late_19=0x19, paired_late_1a=0x1a, paired_late_1b=0x1b})[CASE] or 0x17
local paired = stage ~= 0x17
local env = {
  WHPR_FINE_SCRIPT='in-memory-inner', S=string.format('%02x', stage), T='2300',
  WHPR_DECOR_RASTER_DIR='in-memory-output', WHPR_RSLOW_PC='2f9000'
}
os.getenv=function(k) return env[k] end
io.open=function()
  return {write=function() end, close=function() end, flush=function() end}
end
dofile=function() return function() end end
local output={}
print=function(...)
  local parts={...}
  for i,v in ipairs(parts) do parts[i]=tostring(v) end
  output[#output+1]=table.concat(parts,'\t')
end

local taps, frame_callbacks, scheduled={}, {}, {}
local stop_callbacks,reset_callbacks={},{}
local frame,scanline,actual_x,expected_x,vraddr=2300,160,20,20,0x8432
local state={
  CURPC={value=0x10ea80}, SR={value=0x2200}, USP={value=0x108600},
  SP={value=0x100100}, A6={value=0x108000}
}
local mem={}
function mem:read_u8(a)
  return ({[0x105f02]=4,[0x10b005]=stage,[0x10b004]=2,[0x10c120]=0})[a] or 0
end
function mem:read_u16(a)
  if a==0x3c0006 then return (0xf8+scanline)<<7 end
  if a==0x100100 then return 0 end
  if a==0x108532 and paired then return 0x0301 end
  if a==0x108602 and paired and frame==2700 then return 30<<7 end
  return expected_x<<7
end
function mem:read_u32() return 0x100 end
function mem:install_write_tap(a,b,name,fn) taps[name]=fn; return fn end
function mem:install_read_tap(a,b,name,fn) taps[name]=fn; return fn end
local vram={read=function(_,a) return actual_x<<7 end}
local offset={read=function() return vraddr end}
local machine={
  devices={[':spritegen']={items={['0/m_videoram']=vram,['0/m_vram_offset']=offset}}},
  time={as_double=function() return frame/60+scanline/16000 end},
  exit=function() end,
}
emu={
  item=function(x) return x end,
  add_machine_reset_notifier=function(fn) reset_callbacks[#reset_callbacks+1]=fn; return fn end,
  add_machine_stop_notifier=function(fn) stop_callbacks[#stop_callbacks+1]=fn; return fn end,
  register_stop=function(fn) stop_callbacks[#stop_callbacks+1]=fn; return fn end,
  register_frame_done=function(fn) frame_callbacks[#frame_callbacks+1]=fn; return fn end,
  register_frame=function(fn) frame_callbacks[#frame_callbacks+1]=fn; return fn end,
}
local h={
  mem=mem,cpu={state=state},m=machine,frame=function() return frame end,
  at=function(f,fn) scheduled[#scheduled+1]={f=f,fn=fn} end,
}
assert(load(PROBE,'raster_detail.lua'))()(h)

local function ack(line,usp)
  scanline=line;state.CURPC.value=0x10ea80;state.SR.value=0x2200
  state.USP.value=usp or 0x108600
  taps.detail_ack(0,2,0xffff)
end
local function write_and_resume()
  state.CURPC.value=paired and 0x2f2c0 or 0x10eab0
  taps.detail_data(0,actual_x<<7,0xffff)
  state.CURPC.value=0x100;state.SR.value=0
  taps.detail_address(0,0x1234,0xffff)
end
local function valid_sample(bad)
  expected_x=20;actual_x=20
  ack(160)
  write_and_resume()
  if bad then actual_x=100 end
  -- The second IRQ consumes the sample; an out-of-table USP makes this
  -- synthetic terminal IRQ diagnostic only. It never writes floor data.
  ack(paired and 162 or 161,0x1086a0)
end
local function end_frame()
  for _,e in ipairs(scheduled) do if e.f==frame then e.fn() end end
  for _,fn in ipairs(frame_callbacks) do fn() end
end

if CASE=='dense_one_frame' then
  for i=1,901 do valid_sample(false) end
  end_frame()
else
  local count=({zero_frames=0,one_frame=1,frames_899=899,frames_900=900,
    pixel_error=900,outside_table_write=900,reset=900,gap_only=1,paired_second_row=900,paired_saw=900,paired_water=900,paired_late_19=900,paired_late_1a=900,paired_late_1b=900})[CASE]
  assert(count,CASE)
  for i=1,count do
    frame=2299+i
    valid_sample(CASE=='pixel_error' and i==400)
    end_frame()
  end
end
if CASE=='outside_table_write' then
  ack(160,0x1086a0)
  write_and_resume()
  ack(161,0x1086a2)
elseif CASE=='gap_only' then
  expected_x=20;actual_x=100
  ack(162)
  ack(164) -- the original probe silently discards the unmeasured IRQ
elseif CASE=='reset' then
  for _,fn in ipairs(reset_callbacks) do fn() end
end
for _,fn in ipairs(stop_callbacks) do fn() end
AUDIT_OUTPUT=table.concat(output,'\n')
'''


class LuaRuntime:
    def __init__(self):
        name = ctypes.util.find_library("lua5.4")
        if not name:
            raise RuntimeError(
                "liblua5.4 is required for the raster probe regression; "
                "install the Lua 5.4 shared library before running this test"
            )
        self.lib = ctypes.CDLL(name)
        self.lib.luaL_newstate.restype = ctypes.c_void_p
        self.lib.luaL_openlibs.argtypes = [ctypes.c_void_p]
        self.lib.luaL_loadbufferx.argtypes = [
            ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t,
            ctypes.c_char_p, ctypes.c_char_p,
        ]
        self.lib.luaL_loadbufferx.restype = ctypes.c_int
        self.lib.lua_pcallk.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_ssize_t, ctypes.c_void_p,
        ]
        self.lib.lua_pcallk.restype = ctypes.c_int
        self.lib.lua_getglobal.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        self.lib.lua_getglobal.restype = ctypes.c_int
        self.lib.lua_tolstring.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_size_t),
        ]
        self.lib.lua_tolstring.restype = ctypes.c_char_p
        self.lib.lua_close.argtypes = [ctypes.c_void_p]

    def run(self, probe, case, host=HOST):
        # A long-string delimiter chosen from the source avoids changing the
        # Lua code through string escaping or interpolation.
        separator = "=="
        while "]" + separator + "]" in probe:
            separator += "="
        if not re.fullmatch(r"[a-z0-9_]+", case):
            raise ValueError("Invalid fixture name")
        source = (
            "local PROBE=[" + separator + "[" + probe + "]" + separator + "]\n"
            + "local CASE='" + case + "'\n" + host
        ).encode("utf-8")
        state = self.lib.luaL_newstate()
        if not state:
            raise MemoryError("Could not create Lua state")
        try:
            self.lib.luaL_openlibs(state)
            status = self.lib.luaL_loadbufferx(
                state, source, len(source), b"raster-coverage-test", None,
            )
            if not status:
                status = self.lib.lua_pcallk(state, 0, 0, 0, 0, None)
            if status:
                error = self.lib.lua_tolstring(state, -1, None)
                raise RuntimeError(error.decode("utf-8", errors="replace") if error else "Lua execution failed")
            self.lib.lua_getglobal(state, b"AUDIT_OUTPUT")
            output = self.lib.lua_tolstring(state, -1, None)
            if output is None:
                raise RuntimeError("The in-memory host produced no output")
            return output.decode("utf-8")
        finally:
            self.lib.lua_close(state)


class RasterProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.probe = PROBE_SOURCE.read_text(encoding="utf-8")
        cls.lua = LuaRuntime()

    def run_case(self, case, expected, stage=17):
        output = self.lua.run(self.probe, case)
        floor = [line for line in output.splitlines() if line.startswith("RASTER_FLOOR_RESULT ")]
        self.assertEqual(len(floor), 1, output)
        self.assertTrue(floor[0].startswith(f"RASTER_FLOOR_RESULT {expected} stage={stage} "), output)
        fields = dict(re.findall(r"([a-z0-9_]+)=([0-9]+)", floor[0]))
        self.assertIn("measured_frames", fields, output)
        return output, {name: int(value) for name, value in fields.items()}

    def test_no_samples_fail(self):
        _, fields = self.run_case("zero_frames", "FAIL")
        self.assertEqual(fields["samples"], 0)
        self.assertEqual(fields["measured_frames"], 0)

    def test_one_clean_frame_fails(self):
        _, fields = self.run_case("one_frame", "FAIL")
        self.assertEqual(fields["samples"], 1)
        self.assertEqual(fields["measured_frames"], 1)

    def test_many_samples_in_one_frame_fail(self):
        _, fields = self.run_case("dense_one_frame", "FAIL")
        self.assertEqual(fields["samples"], 901)
        self.assertEqual(fields["measured_frames"], 1)

    def test_899_distinct_frames_fail(self):
        _, fields = self.run_case("frames_899", "FAIL")
        self.assertEqual(fields["measured_frames"], 899)

    def test_900_distinct_clean_frames_pass(self):
        _, fields = self.run_case("frames_900", "PASS")
        self.assertEqual(fields["samples"], 900)
        self.assertEqual(fields["measured_frames"], 900)

    def test_displacement_fails_despite_complete_coverage(self):
        _, fields = self.run_case("pixel_error", "FAIL")
        self.assertEqual(fields["measured_frames"], 900)
        self.assertEqual(fields["max_px"], 80)
        self.assertEqual(fields["bad_frames_gt8"], 1)

    def test_checks_the_second_line_of_each_pair(self):
        for case, stage in (("paired_water", 15), ("paired_saw", 16), ("paired_second_row", 18),
                            ("paired_late_19", 19), ("paired_late_1a", "1a"), ("paired_late_1b", "1b")):
            with self.subTest(stage=stage):
                output, fields = self.run_case(case, "FAIL", stage=stage)
                self.assertIn("RASTER_PAIRED rows=900", output.splitlines())
                self.assertEqual(fields["samples"], 1800)
                self.assertEqual(fields["measured_frames"], 900)
                self.assertEqual(fields["max_px"], 10)
                self.assertEqual(fields["bad_frames_gt8"], 1)

    def test_write_outside_floor_table_fails(self):
        _, fields = self.run_case("outside_table_write", "FAIL")
        self.assertEqual(fields["measured_frames"], 900)
        self.assertEqual(fields["outside_table_writes"], 1)

    def test_reset_fails_despite_complete_coverage(self):
        output, fields = self.run_case("reset", "FAIL")
        self.assertEqual(fields["measured_frames"], 900)
        self.assertIn("RASTER_RESULT FAIL stage=17 reset=1", output.splitlines())

    def test_late_irq_and_unfinished_sample_are_reported(self):
        output, fields = self.run_case("gap_only", "FAIL")
        self.assertEqual(fields["samples"], 1)
        self.assertEqual(fields["measured_frames"], 1)
        # One pending line is lost at the nonadjacent IRQ; the new pending
        # sample has no next-line observation when the host stops.
        self.assertIn(
            "RASTER_COVERAGE measured_frames=1 unmeasured_samples=2",
            output.splitlines(),
        )


def main():
    global PROBE_SOURCE
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--source", type=Path, default=PROBE_SOURCE,
                        help="Lua probe to test (default: adjacent raster_detail.lua)")
    args, unittest_args = parser.parse_known_args()
    PROBE_SOURCE = args.source.expanduser().resolve()
    unittest.main(argv=[__file__, *unittest_args])


if __name__ == "__main__":
    main()

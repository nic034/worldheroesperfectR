#!/usr/bin/env python3
"""Exercise the actual bank observer Lua against original in-memory ROM data.

This verifies reference decoding, mapping evidence and failure reporting.
It does not emulate a CPU, validate WHPR gameplay or certify physical banks.
"""

import json
from pathlib import Path
import re
import unittest

from test_raster_probe import LuaRuntime


SOURCE = Path(__file__).with_name("hardware_banks.lua").read_text(encoding="utf-8")
HOST = r'''
local frame, mapped, reads, writes = 500, 0, 0, 0
local corrupt_bank, corrupt_fixed, fail_read = false, false, false
local counts, events = {bank_writes=23}, {}
local parts = {}
local function word(bank) return 0xa037 + bank * 0x101 end
for bank=0,7 do
  local value=word(bank)
  if CASE=='ambiguous_reference' and bank==3 then value=word(1) end
  parts[#parts+1]=string.rep(string.char(value & 255, value >> 8), 0x80000)
end
local reference=table.concat(parts)
if CASE=='short_reference' then reference=reference:sub(1,-2) end
if CASE=='long_reference' then reference=reference..'x' end
io.open=function(path,mode)
  assert(path=='memory-reference' and mode=='rb')
  if CASE=='missing_reference' then return nil,'fixture missing' end
  return {read=function(_,n) assert(n==0x800001);return reference:sub(1,n) end,
          close=function() return true end}
end
local mem={}
function mem:read_u16(address)
  reads=reads+1
  if fail_read then error('injected read failure') end
  if address>=0x200000 and address<0x300000 then
    local value=word(mapped+1)
    if corrupt_bank and address==0x2fa920 then value=value ~ 0x40 end
    return value
  end
  assert(address>=0x80 and address<0x100000, 'sample outside fixed/cart windows')
  if corrupt_fixed and address==0x4d76c then return word(0) ~ 0x40 end
  return word(0)
end
function mem:read_u8() error('DMACT or other RAM is not bank mapping evidence') end
function mem:write_u16() writes=writes+1;error('observer wrote memory') end
function mem:write_u8() writes=writes+1;error('observer wrote memory') end
local h={mem=mem,frame=function() return frame end}
local function emit(code,details)
  local row={code=code}
  for key,value in pairs(details) do row[key]=value end
  events[#events+1]=row
end
local sampler=assert(load(PROBE,'hardware_banks.lua'))()(h,emit,counts,'memory-reference')
local result
if CASE=='all_banks' or CASE=='stale_dmact' then
  for selector=0,6 do
    mapped=selector;result=sampler.sample(selector);frame=frame+1
    assert(result and result.selector==selector and result.status=='RESOLVED')
  end
elseif CASE=='wrong_bank' then
  mapped=4;result=sampler.sample(2)
elseif CASE=='corrupt_bank' then
  corrupt_bank=true;result=sampler.sample(0)
elseif CASE=='unknown_without_request' then
  corrupt_bank=true;result=sampler.sample(nil)
elseif CASE=='corrupt_fixed' then
  corrupt_fixed=true;result=sampler.sample(0)
elseif CASE=='no_request' then
  mapped=5;result=sampler.sample(nil)
elseif CASE=='invalid_request' then
  result=sampler.sample(7)
elseif CASE=='duplicate_frame' then
  for i=1,20 do result=sampler.sample(0) end
elseif CASE=='reset' then
  result=sampler.sample(0);sampler.reset();sampler.sample(nil)
  frame=frame+1;mapped=5;result=sampler.sample(nil)
  frame=frame+1;result=sampler.sample(5)
elseif CASE=='reset_unresumed' then
  result=sampler.sample(0);sampler.reset()
  frame=frame+1;fail_read=true;result=sampler.sample(nil)
elseif CASE=='read_failure' then
  fail_read=true;result=sampler.sample(0)
elseif CASE=='frame_reversed' then
  result=sampler.sample(0);frame=frame-1;sampler.sample(0)
elseif CASE=='no_sample' then
else
  -- Invalid references must report once and never claim a resolved sample.
  sampler.sample(0);frame=frame+1;sampler.sample(0)
end
local metadata=sampler.finish()
local before=reads
sampler.sample(0)
assert(reads==before,'finish allowed more reads')
local function json(value)
  if type(value)=='string' then return '"'..value:gsub('[%z\1-\31\\"]',function(c)
    return string.format('\\u%04x',c:byte()) end)..'"' end
  if type(value)=='number' or type(value)=='boolean' then return tostring(value) end
  if value==nil then return 'null' end
  local out={}
  for k,v in pairs(value) do out[#out+1]=json(tostring(k))..':'..json(v) end
  return '{'..table.concat(out,',')..'}'
end
AUDIT_OUTPUT=json({counts=counts,events=events,metadata=metadata,
  result=result,reads=reads,writes=writes})
'''


def execute_host(runtime, case):
    if not re.fullmatch(r"[a-z_]+", case):
        raise ValueError("Invalid fixture name")
    delimiter = "===="
    while "]" + delimiter + "]" in SOURCE:
        delimiter += "="
    source = ("local CASE='" + case + "'\nlocal PROBE=[" + delimiter + "[" + SOURCE
              + "]" + delimiter + "]\n" + HOST).encode("utf-8")
    lib = runtime.lib
    state = lib.luaL_newstate()
    if not state:
        raise MemoryError("Could not create Lua state")
    try:
        lib.luaL_openlibs(state)
        status = lib.luaL_loadbufferx(state, source, len(source), b"hardware-banks-test", None)
        if not status:
            status = lib.lua_pcallk(state, 0, 0, 0, 0, None)
        if status:
            raise RuntimeError(lib.lua_tolstring(state, -1, None).decode("utf-8"))
        lib.lua_getglobal(state, b"AUDIT_OUTPUT")
        value = lib.lua_tolstring(state, -1, None)
        if value is None:
            raise RuntimeError("The bank host produced no result")
        return json.loads(value.decode("utf-8"))
    finally:
        lib.lua_close(state)


class HardwareBankTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = LuaRuntime()

    def run_case(self, case):
        result = execute_host(self.runtime, case)
        self.assertEqual(result["writes"], 0, "Observer must be read-only")
        self.assertEqual(result["counts"]["bank_writes"], 23, "Observer changed its caller's bus counts")
        return result

    def test_all_seven_banks_resolve_from_word_swapped_reference(self):
        result = self.run_case("all_banks")
        self.assertEqual(result["events"], {})
        self.assertEqual(result["counts"]["bank_window_samples"], 7)
        self.assertEqual(result["counts"]["bank_window_resolved"], 7)
        self.assertEqual(result["counts"]["bank_window_compared"], 7)
        self.assertEqual(result["counts"]["fixed_window_samples"], 7)

    def test_wrong_known_bank_is_not_hidden_by_requested_selector(self):
        result = self.run_case("wrong_bank")
        event = result["events"]["1"]
        self.assertEqual(event["code"], "BANK_WINDOW_MISMATCH")
        self.assertEqual((event["requested_selector"], event["actual_selector"]), (2, 4))
        self.assertEqual(result["counts"]["bank_window_mismatches"], 1)

    def test_sampling_never_uses_dmact_as_mapping_evidence(self):
        result = self.run_case("stale_dmact")
        self.assertEqual(result["events"], {})
        self.assertEqual(result["counts"]["bank_window_resolved"], 7)

    def test_corrupted_sample_is_unknown_even_without_a_known_request(self):
        for case in ("corrupt_bank", "unknown_without_request"):
            with self.subTest(case=case):
                result = self.run_case(case)
                event = result["events"]["1"]
                self.assertEqual(event["code"], "BANK_WINDOW_MISMATCH")
                self.assertEqual(event["reason"], "unknown_window")
                self.assertEqual(result["result"]["status"], "UNKNOWN")
                self.assertEqual(result["counts"]["bank_window_resolved"], 0)
                self.assertEqual(result["counts"]["bank_window_unknown"], 1)

    def test_fixed_sample_corruption_has_its_own_evidence(self):
        result = self.run_case("corrupt_fixed")
        event = result["events"]["1"]
        self.assertEqual(event["code"], "FIXED_WINDOW_MISMATCH")
        self.assertEqual(event["address"], 0x4D76C)
        self.assertEqual(event["actual"], event["expected"] ^ 0x40)
        self.assertEqual(result["counts"]["bank_window_resolved"], 1)

    def test_ambiguous_reference_is_an_observer_error_not_a_guess(self):
        result = self.run_case("ambiguous_reference")
        self.assertEqual(len(result["events"]), 1)
        event = result["events"]["1"]
        self.assertEqual(event["code"], "OBSERVER_ERROR")
        self.assertIn("ambiguous", event["reason"])
        self.assertFalse(result["metadata"]["reference_ok"])
        self.assertEqual(result["counts"]["bank_window_samples"], 0)
        self.assertEqual(result["reads"], 0)

    def test_missing_or_wrong_size_reference_never_produces_coverage(self):
        for case in ("missing_reference", "short_reference", "long_reference"):
            with self.subTest(case=case):
                result = self.run_case(case)
                self.assertEqual(len(result["events"]), 1)
                self.assertEqual(result["events"]["1"]["code"], "OBSERVER_ERROR")
                self.assertFalse(result["metadata"]["reference_ok"])
                self.assertEqual(result["counts"]["bank_window_resolved"], 0)

    def test_unknown_or_invalid_request_does_not_invent_an_expected_bank(self):
        for case in ("no_request", "invalid_request"):
            with self.subTest(case=case):
                result = self.run_case(case)
                self.assertEqual(result["events"], {})
                self.assertEqual(result["counts"]["bank_window_resolved"], 1)
                self.assertEqual(result["counts"]["bank_window_compared"], 0)

    def test_duplicate_frame_calls_do_not_manufacture_coverage(self):
        result = self.run_case("duplicate_frame")
        self.assertEqual(result["counts"]["bank_window_samples"], 1)
        self.assertEqual(result["counts"]["fixed_window_samples"], 1)
        self.assertEqual(result["reads"], 14)

    def test_reset_pauses_until_a_new_valid_request_without_losing_counters(self):
        result = self.run_case("reset")
        self.assertEqual(result["events"], {})
        self.assertEqual(result["counts"]["bank_window_samples"], 2)
        self.assertEqual(result["counts"]["bank_window_compared"], 2)
        self.assertEqual(result["counts"]["bank_window_paused_frames"], 1)
        self.assertEqual(result["result"]["selector"], 5)
        self.assertFalse(result["metadata"]["paused"])
        self.assertEqual(result["metadata"]["last_pause_frame"], 500)
        self.assertEqual(result["metadata"]["last_resume_frame"], 502)

    def test_unresumed_reset_exposes_pause_and_does_not_read_bios_empty_slots(self):
        result = self.run_case("reset_unresumed")
        self.assertEqual(result["events"], {})
        self.assertEqual(result["counts"]["bank_window_samples"], 1)
        self.assertEqual(result["counts"]["bank_window_paused_frames"], 1)
        self.assertEqual(result["result"]["status"], "PAUSED")
        self.assertTrue(result["metadata"]["paused"])
        self.assertEqual(result["reads"], 14)

    def test_accessor_failure_and_reversed_frame_are_explicit_errors(self):
        for case in ("read_failure", "frame_reversed"):
            with self.subTest(case=case):
                result = self.run_case(case)
                self.assertEqual(result["events"]["1"]["code"], "OBSERVER_ERROR")

    def test_finish_never_creates_a_sample_and_declares_partial_scope(self):
        result = self.run_case("no_sample")
        self.assertEqual(result["counts"]["bank_window_samples"], 0)
        self.assertEqual(result["reads"], 0)
        self.assertIn("no full ROM integrity", result["metadata"]["scope"])


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""Exercise the actual native-exception Lua observer without ROMs or MAME.

This host models the documented debugger console/exceptionpoint protocol, not
68000 instruction execution. CPU exception routing and RTE recovery are covered
separately by the diagnostic ROM controls in hardware_bench.py. The tests here
check startup accounting, bounded details, cleanup and evidence-loss detection.
An unavailable liblua5.4 is an explicit test error, never a skipped success.

Run from any directory:
    python tools/mame/test_hardware_exceptions.py -v
"""

import json
from pathlib import Path
import re
import unittest

from test_raster_probe import LuaRuntime


SOURCE = Path(__file__).with_name("hardware_exceptions.lua").read_text(encoding="utf-8")
CODES = {
    2: "CPU_BUS_ERROR", 3: "CPU_ADDRESS_ERROR", 4: "CPU_ILLEGAL_INSTRUCTION",
    5: "CPU_DIVIDE_BY_ZERO", 6: "CPU_CHK", 7: "CPU_TRAPV",
    8: "CPU_PRIVILEGE_VIOLATION", 9: "CPU_TRACE", 10: "CPU_LINE_A", 11: "CPU_LINE_F",
}

# Only APIs used by the observer are supplied. There is deliberately no CPU
# execution callback, vector-table tap or emulated-memory write capability.
HOST = r'''
local frame, scheduled, lines, ending = 0, {}, {}, 0
local temps, points, next_point, commands, cleared = {}, {}, 1, {}, 0
local events, logs = {}, {}
local counts, injection, reads = {}, false, 0
local env = {WHPR_HW_EXCEPTIONS='1', WHPR_HW_ARM_FRAME='500'}
local version, core = '0.276', 'm68000'
if CASE=='disabled' then env.WHPR_HW_EXCEPTIONS=nil end
if CASE=='wrong_version' then version='0.277' end
if CASE=='wrong_core' then core='m68ec020' end
if CASE=='bad_arm_frame' then env.WHPR_HW_ARM_FRAME='500.5' end
if CASE=='late_install' then frame=501 end
if CASE=='arm_zero' then env.WHPR_HW_ARM_FRAME='0' end
os.getenv=function(k) return env[k] end
print=function(...)
  local a={...};for i,v in ipairs(a) do a[i]=tostring(v) end
  logs[#logs+1]=table.concat(a,' ')
end
emu={app_version=function() return version end}
local function append(s)
  ending=ending+1;lines[ending]=s
end
local console=setmetatable({}, {
  __len=function() return ending end,
  __index=function(_,i) return lines[i] end,
})
local initial_cpu={name='prior-visible-cpu'}
local debugger={consolelog=console,visible_cpu=initial_cpu}
local function listing()
  local active={}
  for index,point in pairs(points) do if point.active then active[#active+1]=index end end
  table.sort(active)
  if #active==0 then append('No exception points currently installed');return end
  append("Device ':maincpu' exception points:")
  for _,index in ipairs(active) do
    local point=points[index]
    append(string.format('%X: %s %s',index,point.enabled and 'enabled' or 'disabled',point.text))
  end
end
function debugger:command(text)
  commands[#commands+1]=text
  if text=='eplist' then listing();return end
  local slot=text:match('^do temp(%d+)=0$')
  if slot then temps[tonumber(slot)]=0;return end
  local vector=text:match('^epset ([0-9A-Fa-f]+),')
  if vector then
    vector=tonumber(vector,16)
    assert(self.visible_cpu.shortname=='m68000','epset must select maincpu')
    if CASE=='setup_rejected' and vector==6 then append('Error: injected command rejection');return end
    points[next_point]={vector=vector,slot=vector-2,text=text,active=true,enabled=true}
    append(string.format('Exception point %X set',next_point))
    next_point=next_point+1
    return
  end
  local query=text:match('^printf "WHPR_EXC_C ([0-9A-Fa-f]+) ')
  if query then
    if injection and CASE=='missing_counter' then return end
    local fields={query}
    for i=0,9 do fields[#fields+1]=string.format('%X',temps[i] or 0) end
    if injection and CASE=='wrong_query' then fields[1]='DEAD' end
    if injection and CASE=='bad_counter_token' then fields[2]='NOHEX' end
    if injection and CASE=='short_counter' then table.remove(fields) end
    append('WHPR_EXC_C '..table.concat(fields,' '))
    if injection and CASE=='duplicate_counter' then append(lines[ending]) end
    return
  end
  local index=text:match('^epclear ([0-9A-Fa-f]+)$')
  if index then
    index=tonumber(index,16)
    if injection and CASE=='cleanup_rejected' then append('Error: injected clear failure');return end
    if not points[index] or not points[index].active then
      append('Invalid exception point number');return
    end
    points[index].active=false;cleared=cleared+1
    append(string.format('Exception point %X cleared',index))
    return
  end
  error('Unsupported host command: '..text)
end
if CASE=='existing_points' then
  points[99]={vector=47,slot=99,text='foreign point',active=true,enabled=true}
end
local function state_entry(value)
  return setmetatable({}, {__index=function(_,key) if key=='value' then return value end end,
    __newindex=function() error('Observer tried to write CPU state') end})
end
local h={cpu={shortname=core,debug={},state={
  CURPC=state_entry(0x10e080),SR=state_entry(0x2700)}}}
function h.frame() return frame end
function h.at(f,fn) scheduled[#scheduled+1]={f=f,fn=fn} end
h.m={debugger=debugger,time={as_double=function() return frame/60 end}}
h.mem={read_u32=function(_,address) reads=reads+1;return 0x10e800+address*16 end}
if CASE=='missing_debugger' then h.m.debugger=nil end
if CASE=='missing_cpu_debugger' then h.cpu.debug=nil end
local function emit(code,fields,state,multiplicity)
  assert(type(multiplicity)=='number' and multiplicity>=1 and multiplicity%1==0)
  events[#events+1]={code=code,fields=fields,state=state,multiplicity=multiplicity,
    detailed=fields~=nil}
end
local function fire(vector,n)
  for _=1,(n or 1) do
    for _,point in pairs(points) do
      if point.active and point.enabled and point.vector==vector then
        local slot=point.slot
        temps[slot]=(temps[slot] or 0)+1
        if temps[slot]<=16 then
          local pc=vector==3 and 0x100001 or 0x10e04c
          append(string.format('WHPR_EXC_D %X %X 10E048 %X 2000 10FFF0 3039 %X 12 34 100ABC',
            vector,temps[slot],pc,frame-2))
        end
      end
    end
  end
end
local install=assert(load(PROBE,'hardware_exceptions.lua'))()
local installed,observer=pcall(install,h,emit,counts)
local audit={installed=installed,visible_cpu_restored=debugger.visible_cpu==initial_cpu}
if not installed then
  audit.install_error=tostring(observer)
else
  if CASE=='duplicate_install' then
    local ok,why=pcall(install,h,emit,counts)
    audit.duplicate_rejected=not ok and tostring(why):find('already installed',1,true)~=nil
  end
  if CASE=='ordinary_vector_reads' then
    for vector=2,11 do h.mem:read_u32(vector*4) end
  end
  if CASE=='startup' or CASE=='startup_suppression' then
    frame=100
    fire(4,CASE=='startup' and 1 or 20)
    assert(observer.sample())
  end
  if CASE=='startup_pending' then frame=499;fire(4) end
  if CASE=='finish_before_arm' then
    frame=100
  elseif CASE=='missed_boundary' then
    frame=501
    observer.sample()
  else
    frame=500
    for _,entry in ipairs(scheduled) do if entry.f==frame then entry.fn() end end
    frame=520
    injection=true
    if CASE=='all_vectors' then
      for vector=2,11 do fire(vector) end
      fire(47)
    elseif CASE=='trap15' then fire(47)
    elseif CASE=='address_context' then fire(3)
    elseif CASE=='startup' then fire(5)
    elseif CASE=='startup_suppression' then fire(4,3)
    elseif CASE=='suppression' then fire(4,25)
    elseif CASE=='malformed_detail' then append('WHPR_EXC_D 4 1 10E048')
    elseif CASE=='bad_detail_token' then
      fire(4);lines[ending]=lines[ending]:gsub('10E048','NOTHEX')
    elseif CASE=='unknown_vector' then
      fire(4);lines[ending]=lines[ending]:gsub('WHPR_EXC_D 4 ','WHPR_EXC_D C ')
    elseif CASE=='duplicate_detail' then fire(4);append(lines[ending])
    elseif CASE=='missing_detail' then fire(4);lines[ending]='an unrelated debugger message'
    elseif CASE=='counter_regression' then
      fire(4);assert(observer.sample());temps[2]=0
    elseif CASE=='counter_jump' then temps[2]=2
    elseif CASE=='console_hole' then fire(4);lines[ending]=nil
    elseif CASE=='console_backwards' then ending=0
    elseif CASE=='console_budget' then for i=1,4097 do append('ordinary log line') end
    elseif CASE=='unknown_marker' then append('WHPR_EXC_OTHER 1')
    elseif CASE=='changed_points' then points[1].text=points[1].text..' changed'
    elseif CASE=='disabled_point' then points[1].enabled=false
    elseif CASE=='deleted_point' then points[1].active=false
    elseif CASE=='unrelated_console' then append('ordinary debugger output')
    elseif CASE=='native_runtime_error' then
      local old=debugger.command
      debugger.command=function(self,text)
        if text:match('^printf') then error('injected debugger runtime failure') end
        return old(self,text)
      end
    end
    observer.sample()
    if CASE=='finish_pending' then frame=599;fire(4) end
    frame=600
  end
  audit.meta=observer.finish()
  local ncommands,nevents=#commands,#events
  audit.finish_idempotent=observer.finish()==audit.meta and #commands==ncommands and #events==nevents
  audit.sample_after_finish=observer.sample()
end
audit.cleared,audit.remaining,audit.reads=cleared,0,reads
for _,point in pairs(points) do if point.active then audit.remaining=audit.remaining+1 end end
audit.events,audit.logs,audit.counts=events,logs,counts
audit.commands=commands
local arrays={[events]=true,[logs]=true,[commands]=true}
local function encode(value)
  local kind=type(value)
  if kind=='nil' then return 'null' end
  if kind=='boolean' or kind=='number' then return tostring(value) end
  if kind=='string' then
    return '"'..value:gsub('[%z\1-\31\\"]',function(c)
      if c=='"' then return '\\"' elseif c=='\\' then return '\\\\' end
      return string.format('\\u%04x',c:byte())
    end)..'"'
  end
  assert(kind=='table','unsupported audit value')
  local parts={}
  if arrays[value] then
    for _,v in ipairs(value) do parts[#parts+1]=encode(v) end
    return '['..table.concat(parts,',')..']'
  end
  for k,v in pairs(value) do parts[#parts+1]=encode(tostring(k))..':'..encode(v) end
  return '{'..table.concat(parts,',')..'}'
end
AUDIT_OUTPUT=encode(audit)
'''


def execute_host(runtime, case):
    if not re.fullmatch(r"[a-z_0-9]+", case):
        raise ValueError("Invalid host case")
    separator = "===="
    while "]" + separator + "]" in SOURCE:
        separator += "="
    code = ("local CASE=" + json.dumps(case) + "\nlocal PROBE=[" + separator + "["
            + SOURCE + "]" + separator + "]\n" + HOST).encode("utf-8")
    lib = runtime.lib
    state = lib.luaL_newstate()
    if not state:
        raise MemoryError("Could not create Lua state")
    try:
        lib.luaL_openlibs(state)
        status = lib.luaL_loadbufferx(state, code, len(code), b"hardware-exceptions-test", None)
        if not status:
            status = lib.lua_pcallk(state, 0, 0, 0, 0, None)
        if status:
            raise RuntimeError(lib.lua_tolstring(state, -1, None).decode("utf-8"))
        lib.lua_getglobal(state, b"AUDIT_OUTPUT")
        result = lib.lua_tolstring(state, -1, None)
        if result is None:
            raise RuntimeError("The Lua host did not produce its audit result")
        return json.loads(result.decode("utf-8"))
    finally:
        lib.lua_close(state)


class HardwareExceptionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = LuaRuntime()

    def run_case(self, case):
        result = execute_host(self.runtime, case)
        self.assertTrue(result["visible_cpu_restored"], result)
        return result

    def assert_healthy(self, result):
        self.assertTrue(result["installed"], result)
        meta = result["meta"]
        self.assertTrue(meta["enabled"] and meta["healthy"] and meta["closed"], result)
        self.assertTrue(meta["startup_closed"], result)
        self.assertEqual(meta["observer_errors"], 0, result)
        self.assertEqual(result["remaining"], 0, result)
        self.assertEqual(result["cleared"], 10, result)
        self.assertTrue(result["finish_idempotent"], result)
        self.assertFalse(result["sample_after_finish"], result)
        self.assertNotIn("OBSERVER_ERROR", [e["code"] for e in result["events"]])

    def test_baseline_closes_only_its_ten_points(self):
        result = self.run_case("baseline")
        self.assert_healthy(result)
        self.assertEqual(result["events"], [])
        self.assertEqual(result["counts"]["cpu_exceptions"], 0)
        self.assertEqual(result["meta"]["coverage_start_frame"], 0)
        self.assertEqual(result["meta"]["backend"], "mame-epset")
        self.assertEqual(len([s for s in result["commands"] if s.startswith("epset ")]), 10)

    def test_all_ten_native_vectors_are_counted(self):
        result = self.run_case("all_vectors")
        self.assert_healthy(result)
        self.assertCountEqual([e["code"] for e in result["events"]], CODES.values())
        self.assertEqual(result["counts"]["cpu_exceptions"], 10)
        self.assertEqual(result["counts"]["cpu_exceptions_armed"], 10)
        self.assertEqual(result["counts"]["cpu_exceptions_startup"], 0)
        for vector, code in CODES.items():
            with self.subTest(vector=vector):
                event = next(e for e in result["events"] if e["code"] == code)
                self.assertEqual(event["fields"]["vector"], vector)
                self.assertEqual(event["multiplicity"], 1)
                self.assertEqual(result["meta"]["native_counts"][code], 1)

    def test_trap15_and_ordinary_vector_reads_are_not_exceptions(self):
        for case in ("trap15", "ordinary_vector_reads", "unrelated_console"):
            with self.subTest(case=case):
                result = self.run_case(case)
                self.assert_healthy(result)
                self.assertEqual(result["events"], [])
                self.assertEqual(result["counts"]["cpu_exceptions"], 0)
                if case == "ordinary_vector_reads":
                    self.assertEqual(result["reads"], 10)

    def test_native_pc_and_collection_time_have_explicit_separate_meanings(self):
        result = self.run_case("address_context")
        self.assert_healthy(result)
        event = result["events"][0]
        self.assertEqual(event["state"]["pc"], 0x10E048)  # CURPC, not pipeline PC.
        self.assertEqual(event["fields"]["pipeline_pc"], 0x100001)
        self.assertEqual(event["state"]["frame"], 520)
        self.assertEqual(event["fields"]["exception_screen_frame"], 518)
        self.assertAlmostEqual(event["state"]["time"], 520 / 60)
        self.assertEqual(event["fields"]["context_time"], "lua_collection")
        self.assertEqual(event["fields"]["context_stage"], "native_hook_before_stack")
        self.assertEqual(event["fields"]["sp"], 0x10FFF0)
        self.assertIn("supervisor", result["meta"]["sp_basis"])

    def test_startup_is_preserved_and_tagged_before_the_arm_boundary(self):
        result = self.run_case("startup")
        self.assert_healthy(result)
        events = result["events"]
        self.assertEqual([e["fields"]["observation_phase"] for e in events], ["startup", "armed"])
        self.assertEqual([e["state"]["observation_phase"] for e in events], ["startup", "armed"])
        self.assertEqual(result["counts"]["cpu_exceptions"], 2)
        self.assertEqual(result["counts"]["cpu_exceptions_startup"], 1)
        self.assertEqual(result["counts"]["cpu_exceptions_armed"], 1)
        self.assertEqual(result["meta"]["startup_counts"][CODES[4]], 1)
        self.assertEqual(result["meta"]["armed_counts"][CODES[5]], 1)

    def test_native_count_keeps_all_occurrences_beyond_sixteen_details(self):
        result = self.run_case("suppression")
        self.assert_healthy(result)
        self.assertEqual(len(result["events"]), 17)
        self.assertEqual(sum(e["multiplicity"] for e in result["events"]), 25)
        bulk = result["events"][-1]
        self.assertFalse(bulk["detailed"])
        self.assertNotIn("fields", bulk)
        self.assertEqual(bulk["multiplicity"], 9)
        self.assertEqual(result["counts"]["cpu_exception_details"], 16)
        self.assertEqual(result["counts"]["cpu_exception_details_suppressed"], 9)
        self.assertEqual(result["meta"]["native_counts"][CODES[4]], 25)

    def test_arm_callback_drains_pending_startup_before_changing_phase(self):
        result = self.run_case("startup_pending")
        self.assert_healthy(result)
        self.assertEqual(result["counts"]["cpu_exceptions_startup"], 1)
        self.assertEqual(result["counts"]["cpu_exceptions_armed"], 0)
        event = result["events"][0]
        self.assertEqual(event["state"]["frame"], 500)
        self.assertEqual(event["fields"]["observation_phase"], "startup")
        self.assertEqual(event["fields"]["exception_screen_frame"], 497)

    def test_finish_drains_pending_native_events_before_cleanup(self):
        result = self.run_case("finish_pending")
        self.assert_healthy(result)
        self.assertEqual(result["counts"]["cpu_exceptions_armed"], 1)
        event = result["events"][0]
        self.assertEqual(event["state"]["frame"], 600)
        self.assertEqual(event["fields"]["observation_phase"], "armed")
        self.assertEqual(result["meta"]["last_poll_frame"], 600)

    def test_suppression_does_not_reset_or_erase_counts_at_arm(self):
        result = self.run_case("startup_suppression")
        self.assert_healthy(result)
        self.assertEqual(result["counts"]["cpu_exceptions"], 23)
        self.assertEqual(result["counts"]["cpu_exceptions_startup"], 20)
        self.assertEqual(result["counts"]["cpu_exceptions_armed"], 3)
        self.assertEqual(result["counts"]["cpu_exception_details_suppressed"], 7)
        bulk = [e for e in result["events"] if not e["detailed"]]
        self.assertEqual([(e["state"]["observation_phase"], e["multiplicity"]) for e in bulk],
                         [("startup", 4), ("armed", 3)])

    def test_missing_support_or_wrong_configuration_is_an_explicit_error(self):
        expected = {
            "disabled": "WHPR_HW_EXCEPTIONS=1", "wrong_version": "MAME 0.276",
            "wrong_core": "m68000 core", "missing_debugger": "-debug -debugger none",
            "missing_cpu_debugger": "debugger interface", "bad_arm_frame": "arm frame",
            "late_install": "installed after arm frame", "existing_points": "eplist",
        }
        for case, message in expected.items():
            with self.subTest(case=case):
                result = self.run_case(case)
                self.assertFalse(result["installed"], result)
                self.assertIn(message, result["install_error"])
                self.assertEqual(result["cleared"], 0)
                self.assertEqual(result["remaining"], int(case == "existing_points"))

    def test_partial_setup_cleans_up_only_successfully_created_points(self):
        result = self.run_case("setup_rejected")
        self.assertFalse(result["installed"])
        self.assertIn("injected command rejection", result["install_error"])
        self.assertEqual(result["cleared"], 4)
        self.assertEqual(result["remaining"], 0)

    def test_duplicate_install_does_not_replace_the_first_observer(self):
        result = self.run_case("duplicate_install")
        self.assertTrue(result["duplicate_rejected"])
        self.assert_healthy(result)

    def test_incomplete_or_corrupt_native_evidence_is_never_healthy(self):
        expected = {
            "missed_boundary": "boundary was missed",
            "malformed_detail": "malformed native exception detail",
            "bad_detail_token": "invalid native hexadecimal field",
            "unknown_vector": "malformed native exception detail",
            "duplicate_detail": "detail sequence is incomplete",
            "missing_detail": "counter/detail mismatch",
            "counter_regression": "counter moved backwards",
            "counter_jump": "counter/detail mismatch",
            "console_hole": "unread line was lost",
            "console_backwards": "sequence moved backwards",
            "console_budget": "collection budget exceeded",
            "unknown_marker": "malformed native observer console marker",
            "missing_counter": "counter response missing",
            "duplicate_counter": "invalid or duplicate native counter response",
            "wrong_query": "invalid or duplicate native counter response",
            "bad_counter_token": "invalid native hexadecimal field",
            "short_counter": "invalid or duplicate native counter response",
            "native_runtime_error": "injected debugger runtime failure",
        }
        for case, message in expected.items():
            with self.subTest(case=case):
                result = self.run_case(case)
                self.assertTrue(result["installed"])
                self.assertFalse(result["meta"]["healthy"])
                self.assertTrue(result["meta"]["closed"])
                self.assertEqual(result["meta"]["observer_errors"], 1)
                self.assertIn(message, result["meta"]["failure"])
                errors = [e for e in result["events"] if e["code"] == "OBSERVER_ERROR"]
                self.assertEqual(len(errors), 1)
                self.assertTrue(any("HARDWARE_OBSERVER_ERROR" in line for line in result["logs"]))
                self.assertTrue(result["finish_idempotent"])
                self.assertEqual(result["counts"]["cpu_exceptions"], int(case == "counter_regression"))

    def test_exceptionpoint_tampering_or_failed_cleanup_invalidates_finish(self):
        for case in ("changed_points", "disabled_point", "deleted_point", "cleanup_rejected"):
            with self.subTest(case=case):
                result = self.run_case(case)
                self.assertFalse(result["meta"]["healthy"])
                self.assertEqual(result["meta"]["observer_errors"], 1)
                self.assertEqual([e["code"] for e in result["events"]], ["OBSERVER_ERROR"])
                if case != "cleanup_rejected":
                    self.assertIn("exceptionpoints changed", result["meta"]["failure"])

    def test_finishing_before_arm_explicitly_reports_unclosed_startup(self):
        result = self.run_case("finish_before_arm")
        self.assertTrue(result["meta"]["healthy"])
        self.assertFalse(result["meta"]["startup_closed"])
        self.assertTrue(result["meta"]["closed"])
        self.assertEqual(result["meta"]["last_poll_frame"], 100)

    def test_arm_at_zero_closes_startup_during_installation(self):
        result = self.run_case("arm_zero")
        self.assert_healthy(result)
        self.assertEqual(result["meta"]["arm_frame"], 0)


if __name__ == "__main__":
    unittest.main()

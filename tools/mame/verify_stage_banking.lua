-- Exercise the assembled stage hook with a controlled caller and latch state.
local machine = manager.machine
local cpu = machine.devices[":maincpu"]
local memory = cpu.spaces.program
local state = cpu.state
local stack, return_loop = 0x10f200, 0x10f210
local cases = {
  {from=0, mode=1, parent=0x10028, stage=0x18, bank=4, writes="2,4"},
  {from=4, mode=1, parent=0x10028, stage=0x19, bank=5, writes="5"},
  {from=5, mode=1, parent=0x10028, stage=0x1b, bank=5, writes="5"},
  {from=6, mode=1, parent=0x20028, stage=0x15, bank=0, writes="0"},
  {from=6, mode=0, parent=0x10028, stage=0x16, bank=0, writes="0"},
}
local frame, index = 0, 0
local bank_tap, active_tap
local observed

local function start(case)
  observed = nil
  memory:write_u16(0x2ffff0, case.from)
  memory:write_u8(0x105f02, case.from)
  memory:write_u8(0x105f00, case.mode)
  memory:write_u8(0x105f7e, 0xa5)
  memory:write_u8(0x105f7f, case.stage)
  memory:write_u8(0x10b005, 0)
  memory:write_u16(return_loop, 0x60fe)
  memory:write_u32(stack, return_loop)
  memory:write_u32(stack + 4, case.parent)
  state.SR.value = 0x231b
  state.SP.value = stack
  state.A6.value = 0x108000
  state.PC.value = 0x4d5ce
  observed = {writes={}, active={}}
end

local function verify(case)
  assert(table.concat(observed.writes, ",") == case.writes, "wrong latch sequence")
  assert(#observed.active == 1 and observed.active[1] == case.bank, "wrong DMACT write")
  assert(memory:read_u8(0x105f02) == case.bank, "wrong DMACT after return")
  assert(state.SR.value & 0x0700 == 0x0300, "interrupt mask was left changed")
  assert(state.SP.value == stack + 4 and state.CURPC.value == return_loop,
         "stack or continuation changed")
  assert(memory:read_u8(0x10b005) == (case.bank == 0 and 0 or case.stage), "wrong stage")
  print(string.format("STAGE_BANK %d -> %d writes=%s", case.from, case.bank, case.writes))
end

emu.register_frame_done(function()
  frame = frame + 1
  if frame < 500 then return end
  if not bank_tap then
    bank_tap = memory:install_write_tap(0x2ffff0, 0x2ffff1, "stage_latch", function(_, value, mask)
      if not observed then return end
      assert(mask == 0xffff and state.SR.value & 0x0700 == 0x0700, "unprotected latch write")
      observed.writes[#observed.writes + 1] = value
    end)
    active_tap = memory:install_write_tap(0x105f02, 0x105f03, "stage_active", function(_, value, mask)
      if not observed then return end
      assert(mask == 0xff00 and state.SR.value & 0x0700 == 0x0700, "unprotected DMACT write")
      observed.active[#observed.active + 1] = value >> 8
    end)
  end
  if index > 0 then verify(cases[index]) end
  index = index + 1
  if index > #cases then
    print("WHPR_RESULT stage_banking PASS")
    machine:exit()
  else
    start(cases[index])
  end
end)

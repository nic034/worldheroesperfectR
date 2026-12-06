-- Original synthetic CPU fixture.  Use only with hardware_fixture.py's ROM.
-- It validates observer sensors; it is not a WHPR gameplay/hardware verdict.
-- The intentional access is executed by the 68000, not by a Lua memory write.
return function(h)
  local name = os.getenv('WHPR_HW_CASE') or 'baseline'
  local ids = {baseline=1,port_alias=2,bank_byte=3,bank_range=4,bank_irq=5,
               vram_byte=6,watchdog_gap=7,reset=8}
  assert(ids[name], 'unknown WHPR_HW_CASE: '..name)
  local mem, cpu = h.mem, h.cpu
  local base, mailbox = 0x10e000, 0x10fd00
  local injected, observed, max_loops, reset_requested = false, false, 0, false
  local identified = false
  local code = {}
  local function word(value) code[#code+1] = value & 0xffff end
  local function long(value) word(value >> 16); word(value) end
  local function move_b(value, address) word(0x13fc); word(value); long(address) end
  local function move_w(value, address) word(0x33fc); word(value); long(address) end
  local function sr(value) word(0x46fc); word(value) end
  local function offset() return #code * 2 end
  local function branch(target)
    local at = offset(); word(0x6000); word(target - (at + 2))
  end

  sr(0x2700)
  move_b(0, 0x3a0013) -- cart vectors: the original fixture supplies an IRQ RTE
  move_w(0, 0x3c0006) -- no display-position IRQ timer
  move_w(7, 0x3c000c) -- acknowledge pending IRQs before the IRQ-window case
  move_b(0, 0x105f00); move_b(0, 0x105f02); move_b(0, 0x105f0d)
  move_w(0, 0x2ffff0)
  move_w(1, 0x3c0004)
  -- Clear the 381 SCB3 entries so leftover BIOS sprites are not test inputs.
  move_w(0x8200, 0x3c0000)
  word(0x303c); word(380) -- MOVE.W #380,D0
  local clear = offset()
  word(0x4279); long(0x3c0002) -- CLR.W VRAM data
  local db = offset(); word(0x51c8); word(clear - (db + 2))
  move_b(0, 0x300001) -- establish a valid kick even in the starvation case

  if name == 'port_alias' then move_w(1, 0x2fffe0)
  elseif name == 'bank_byte' then move_b(1, 0x2ffff1)
  elseif name == 'bank_range' then move_w(7, 0x2ffff0)
  elseif name == 'bank_irq' then
    move_b(2, 0x105f02); move_b(1, 0x105f0d)
    move_w(7, 0x3c000c)
    sr(0x2000); move_w(1, 0x2ffff0); sr(0x2700)
    move_b(0, 0x105f02); move_b(0, 0x105f0d)
    move_w(0, 0x2ffff0)
  elseif name == 'vram_byte' then move_b(1, 0x3c0002)
  end

  -- This marker can only be reached after the CPU executes the case access.
  move_w(ids[name], mailbox + 2)
  move_w(0xa55a, mailbox)
  local loop = offset()
  if name ~= 'watchdog_gap' then move_b(0, 0x300001) end
  word(0x52b9); long(mailbox + 4) -- ADDQ.L #1,loop counter
  word(0x323c); word(0x1fff) -- MOVE.W #$1fff,D1
  word(0x51c9); word(0xfffe) -- DBRA D1,* (~7 ms between kicks at 12 MHz)
  branch(loop)

  local function sample()
    if injected and mem:read_u16(mailbox) == 0xa55a and mem:read_u16(mailbox + 2) == ids[name] then
      observed = true
      max_loops = math.max(max_loops, mem:read_u32(mailbox + 4))
    end
  end
  local function is_fixture()
    return mem:read_u32(0x180) == 0x53594e54 and mem:read_u32(0x184) == 0x48455449
  end
  h.at(1, function()
    identified = is_fixture()
    assert(identified, 'hardware_fixture.lua requires the original whprdiag synthetic cartridge')
  end)
  if not h.aes then
    h.at(490, function()
      assert(identified, 'synthetic cartridge was not identified before slot preparation')
      -- The MVS BIOS scans empty slots and may leave one selected.  Select
      -- cslot1 before observer arm; this is fixture setup, not a CPU sensor
      -- stimulus or a claim that the cartridge passed the normal BIOS boot.
      mem:write_u8(0x380021, 0)
      print('HW_FIXTURE_PREPARE synthetic=1 slot=0 frame=' .. h.frame())
    end)
  end
  h.at(500, function()
    assert(is_fixture(),
      'hardware_fixture.lua requires the original whprdiag synthetic cartridge')
    for i, value in ipairs(code) do mem:write_u16(base + (i-1)*2, value) end
    mem:write_u32(mailbox, 0); mem:write_u32(mailbox + 4, 0)
    cpu.state['SR'].value = 0x2700
    cpu.state['SP'].value = 0x10fff0
    cpu.state['PC'].value = base
    injected = true
    print(string.format('HW_FIXTURE_START case=%s synthetic=1 frame=%d entry=%06x bytes=%d', name, h.frame(), base, #code*2))
  end)
  if name == 'reset' then
    h.at(560, function()
      sample()
      reset_requested = true
      print('HW_FIXTURE_RESET synthetic=1 intentionally_undeclared=1')
      h.m:soft_reset()
    end)
  end
  emu.register_frame_done(sample)
  h.at(900, function()
    sample()
    print(string.format('HW_FIXTURE_RESULT case=%s synthetic=1 cpu_executed=%d loops_seen=%d resets_requested=%d %s',
      name, observed and 1 or 0, max_loops, reset_requested and 1 or 0,
      observed and max_loops > 0 and 'PASS' or 'FAIL'))
    h.m:exit()
  end)
end

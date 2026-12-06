-- Original synthetic CPU fixture.  Use only with hardware_fixture.py's ROM.
-- It validates observer sensors; it is not a WHPR gameplay/hardware verdict.
-- MMIO faults are executed by the 68000. ROM-corruption controls explicitly
-- use emulator-only direct writes and log their origin separately.
return function(h)
  local name = os.getenv('WHPR_HW_CASE') or 'baseline'
  local ids = {baseline=1,port_alias=2,bank_byte=3,bank_range=4,bank_irq=5,
               vram_byte=6,watchdog_gap=7,reset=8,bank_window=9,fixed_window=10,
               cpu_illegal=11,cpu_address=12,cpu_divide=13,cpu_privilege=14,
               cpu_chk=15,cpu_trapv=16,cpu_trace=17,cpu_line_a=18,cpu_line_f=19,
               vector_reads=20,trap15=21,cpu_illegal_startup=22,
               video_integrity=23,vram_readback=24,sprite_range=25,vram_address=26}
  local vectors = {cpu_address=3,cpu_illegal=4,cpu_divide=5,cpu_chk=6,cpu_trapv=7,
    cpu_privilege=8,cpu_trace=9,cpu_line_a=10,cpu_line_f=11,cpu_illegal_startup=4,trap15=47}
  assert(ids[name], 'unknown WHPR_HW_CASE: '..name)
  local mem, cpu = h.mem, h.cpu
  local video = ids[name] >= 23
  local video_words = {[0x40]=name == 'sprite_range' and 0x2000 or 0x12, [0x41]=0x0300,
    [0x7123]=0x4077, [0x8000]=0x0fed, [0x8001]=0x0fff, [0x8201]=0xf801, [0x8401]=0x0500,
    [0x7fff]=0x1357, [0x0000]=0x2468, [0x87ff]=0xaaaa}
  local base, mailbox = 0x10e000, 0x10fd00
  local injected, observed, max_loops, reset_requested = false, false, 0, false
  local identified = false
  local is_fixture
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
  -- Keep the valid bank mapped across a real frame sample before any fault.
  -- ~34 ms at 12 MHz, below the 100 ms kick budget, executed by the CPU.
  word(0x343c); word(0x9fff); word(0x51ca); word(0xfffe)
  if video then
    local function address(a) move_w(a, 0x3c0000) end
    local function data(a) move_w(video_words[a], 0x3c0002) end
    address(0x40); data(0x40); data(0x41)
    address(0x7123); data(0x7123)
    address(0x8001); data(0x8001)
    address(0x8201); data(0x8201)
    address(0x8401); data(0x8401)
    address(0x7fff); data(0x7fff); data(0)
    -- Upper VRAM aliases 0xffff to 0x87ff and wraps only within that bank.
    address(0xffff); data(0x87ff); data(0x8000)
    move_w(0xffff, 0x3c0004); address(0x8000); data(0x8000); data(0x87ff)
  end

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
  elseif name == 'cpu_illegal' then word(0x4afc)
  elseif name == 'cpu_address' then word(0x3039); long(0x100001)
  elseif name == 'cpu_divide' then word(0x80fc); word(0)
  elseif name == 'cpu_privilege' then sr(0); sr(0x2700)
  elseif name == 'cpu_chk' then word(0x7001); word(0x41bc); word(0)
  elseif name == 'cpu_trapv' then word(0x003c); word(2); word(0x4e76)
  elseif name == 'cpu_trace' then word(0x007c); word(0x8000); word(0x4e71)
  elseif name == 'cpu_line_a' then word(0xa000)
  elseif name == 'cpu_line_f' then word(0xf000)
  elseif name == 'trap15' then word(0x4e4f)
  elseif name == 'vector_reads' then
    for vector=2,11 do word(0x2039); long(vector*4) end
    word(0x2039); long(47*4)
  end
  local resume = base + offset()

  -- This marker can only be reached after the CPU executes the case access.
  move_w(ids[name], mailbox + 2)
  move_w(0xa55a, mailbox)
  local loop = offset()
  if name ~= 'watchdog_gap' then move_b(0, 0x300001) end
  word(0x52b9); long(mailbox + 4) -- ADDQ.L #1,loop counter
  word(0x323c); word(0x1fff) -- MOVE.W #$1fff,D1
  word(0x51c9); word(0xfffe) -- DBRA D1,* (~7 ms between kicks at 12 MHz)
  branch(loop)

  local startup_code, startup_resume, startup_recovered
  if name == 'cpu_illegal_startup' then
    local main_code = code
    code = {}
    sr(0x2700); move_b(0, 0x3a0013); move_b(0, 0x300001)
    word(0x4afc)
    startup_resume = base + offset()
    move_w(0xa55a, mailbox)
    local early_loop = offset()
    move_b(0, 0x300001)
    word(0x323c); word(0x1fff); word(0x51c9); word(0xfffe)
    branch(early_loop)
    startup_code, code = code, main_code
  end

  local function inject(program, continuation)
    assert(identified and is_fixture(), 'CPU injection requires the original synthetic fixture')
    for i, value in ipairs(program) do mem:write_u16(base + (i-1)*2, value) end
    local handler_vectors = {2,3,4,5,6,7,8,9,10,11,47}
    for _, vector in ipairs(handler_vectors) do
      local handler = {}
      if vector == 2 or vector == 3 then handler = {0x4fef,0x0008} end
      -- Drop the address-error extension when present, restore supervisor
      -- mode with trace disabled, fix saved PC, witness the handler, then RTE.
      local body = {0x3ebc,0x2700,0x2f7c,continuation>>16,continuation&0xffff,0x0002,
                    0x33fc,vector,0x0010,0xfd10,0x4e73}
      for _, value in ipairs(body) do handler[#handler+1] = value end
      for i, value in ipairs(handler) do mem:write_u16(0x10e800 + vector*0x20 + (i-1)*2, value) end
    end
    mem:write_u32(mailbox, 0); mem:write_u32(mailbox + 4, 0); mem:write_u16(mailbox + 0x10, 0)
    cpu.state['SR'].value = 0x2700
    cpu.state['SP'].value = 0x10fff0
    cpu.state['USP'].value = 0x10fc00
    cpu.state['PC'].value = base
  end

  local function sample()
    if injected and mem:read_u16(mailbox) == 0xa55a and mem:read_u16(mailbox + 2) == ids[name] then
      observed = true
      max_loops = math.max(max_loops, mem:read_u32(mailbox + 4))
    end
  end
  function is_fixture()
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
  if startup_code then
    if not h.aes then h.at(390, function()
      assert(identified, 'synthetic cartridge not identified before startup preparation')
      mem:write_u8(0x380021, 0)
    end) end
    h.at(400, function() inject(startup_code, startup_resume) end)
    h.at(450, function()
      startup_recovered = mem:read_u16(mailbox) == 0xa55a and mem:read_u16(mailbox + 0x10) == 4
      assert(startup_recovered, 'synthetic startup exception did not recover')
    end)
  end
  h.at(500, function()
    assert(is_fixture(),
      'hardware_fixture.lua requires the original whprdiag synthetic cartridge')
    inject(code, resume)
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
  if name == 'bank_window' or name == 'fixed_window' then
    local address = name == 'bank_window' and 0x201010 or 0x1010
    local original
    h.at(520, function()
      assert(identified and is_fixture(), 'ROM corruption requires the original synthetic fixture')
      original = mem:read_u16(address)
      mem:write_direct_u16(address, original ~ 0x0040)
      assert(mem:read_u16(address) == (original ~ 0x0040), 'synthetic ROM corruption was not applied')
    end)
    h.at(540, function()
      assert(identified and is_fixture() and original, 'synthetic ROM corruption was not initialized')
      mem:write_direct_u16(address, original)
      assert(mem:read_u16(address) == original, 'synthetic ROM was not restored')
      print(string.format('HW_FIXTURE_INJECTION case=%s origin=emulator_fault_injection address=%06x restored=1 PASS',
        name, address))
    end)
  end
  local video_ram
  if video then
    local items = h.m.devices[':spritegen'].items
    video_ram = emu.item(items['0/m_videoram'])
    if name == 'vram_readback' then
      for i, address in ipairs({0x0040, 0x7123}) do
        local start = 530 + (i-1)*60
        h.at(start, function()
          assert(is_fixture() and video_ram:read(address) == video_words[address])
          video_ram:write(address, video_words[address] ~ 1)
          assert(video_ram:read(address) == (video_words[address] ~ 1))
        end)
        h.at(start + 40, function()
          assert(is_fixture()); video_ram:write(address, video_words[address])
          print(string.format('HW_FIXTURE_VRAM_INJECTION address=%04x restored=1', address))
        end)
      end
    elseif name == 'vram_address' then
      h.at(530, function()
        assert(is_fixture()); emu.item(items['0/m_vram_offset']):write(0, 0x7123)
      end)
    end
  end
  emu.register_frame_done(sample)
  h.at(900, function()
    sample()
    if video then
      for address, expected in pairs(video_words) do
        assert(video_ram:read(address) == expected, string.format('fixture VRAM %04x differs', address))
      end
      print('HW_FIXTURE_VIDEO case=' .. name .. ' fixed_and_sprite_words=10 PASS')
    end
    if vectors[name] then
      local vector = startup_code and startup_recovered and 4 or mem:read_u16(mailbox + 0x10)
      local recovered = vector == vectors[name] and observed and max_loops > 0
      print(string.format('HW_FIXTURE_EXCEPTION case=%s vector=%d phase=%s recovered=%d %s',
        name, vector, startup_code and 'startup' or 'armed', recovered and 1 or 0, recovered and 'PASS' or 'FAIL'))
    end
    print(string.format('HW_FIXTURE_RESULT case=%s synthetic=1 cpu_executed=%d loops_seen=%d resets_requested=%d %s',
      name, observed and 1 or 0, max_loops, reset_requested and 1 or 0,
      observed and max_loops > 0 and 'PASS' or 'FAIL'))
    h.m:exit()
  end)
end

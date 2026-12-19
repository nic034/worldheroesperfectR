-- Original synthetic diagnostic only. The CPU executes all checks itself.
-- Lua redirects execution once after BIOS startup and reads the mailbox.
local machine = manager.machine
local cpu = assert(machine.devices[":maincpu"])
local memory = assert(cpu.spaces["program"])
local frame = 0
local armed = false
local done = false
local mail = 0x10f000
local timing_path = os.getenv('WHPR_ROSTER_TIMING')
local debugger, cursor
local function timing_poll()
  if not debugger then return end
  local log = debugger.consolelog
  assert(#log >= cursor, 'debugger log sequence moved backwards')
  for i=cursor+1,#log do
    local line = assert(log[i], 'missing debugger console line')
    if line:match('^ROSTER_CYCLE ') then print(line) end
  end
  cursor = #log
end
local function timing_arm()
  if not timing_path then return end
  debugger = assert(machine.debugger, 'timing needs MAME debugger')
  debugger.visible_cpu = cpu
  local f = assert(io.open(timing_path, 'r'))
  for row in f:lines() do
    local group, enter, leave, record = row:match('^(%d+) (%x+) (%x+) (%x+)$')
    assert(group, 'malformed timing point')
    for phase,address in pairs({E=enter,L=leave}) do
      local before = #debugger.consolelog
      debugger:command(string.format('bpset %s,a6==%s,{printf "ROSTER_CYCLE %s %s %%X",totalcycles;g}',
                                     address, record, group, phase))
      assert(#debugger.consolelog == before+1 and debugger.consolelog[before+1]:match('^Breakpoint .* set$'),
             'timing breakpoint could not be installed')
    end
  end
  f:close()
  cursor = #debugger.consolelog
end
local function read(offset) return memory:read_u32(mail + offset) & 0xffffffff end
emu.register_frame_done(function()
  frame = frame + 1
  if done then return end
  if frame == 490 and machine.system.name == 'neogeo' then
    memory:write_u8(0x380021, 0) -- select slot 1 after BIOS scanning
  end
  if frame == 500 then
    assert(memory:read_u32(0x180) == 0x524f5354 and memory:read_u32(0x184) == 0x45522d44
           and memory:read_u32(0x188) == 0x4941472d and memory:read_u32(0x18c) == 0x32303236,
           'refusing to redirect: original ROSTER-DIAG-2026 signature missing')
    memory:write_u32(mail, 0)
    cpu.state['SR'].value = 0x2700
    cpu.state['SP'].value = 0x10fff0
    cpu.state['USP'].value = 0x10e800
    cpu.state['PC'].value = 0x1000
    timing_arm()
    armed = true
    print('ROSTER_ARMED frame=' .. frame)
  end
  if armed then
    timing_poll()
    local magic = read(0)
    if magic == 0x50415353 or magic == 0x4641494c then
      local counts = {}
      for i=0,15 do counts[#counts+1] = tostring(read(0x30 + i*4)) end
      print(string.format('ROSTER_RESULT {"magic":%u,"completed":%u,"group":%u,"failure":%u,"d0":%u,"sr":%u,"base":%u,"group_counts":[%s],"frame":%u}',
        magic, read(4), read(8), read(12), read(16), memory:read_u16(mail+0x14), read(24), table.concat(counts,','), frame))
      done = true
      machine:exit()
    end
  end
end)

-- Drive the visible speed menu and observe native X writes.
return function(h, active)
  local mem, cpu = h.mem, h.cpu
  local native = assert(tonumber(os.getenv('WHPR_TURBO_NATIVE_PC'), 16))
  local scaled = assert(tonumber(os.getenv('WHPR_TURBO_SCALED_PC'), 16))
  local taps, unbiased, faster, errors = {}, {0, 0}, {0, 0}, 0
  local spritegen = h.m.devices[':spritegen']
  local vram = emu.item(spritegen.items['0/m_videoram'])
  local vram_address = emu.item(spritegen.items['0/m_vram_offset'])
  local selection = os.getenv('WHPR_NATIVE_TURBO')
  local input = selection == 'p2' and h.p2 or h.p1
  local before, transitions, labels, restored, writes = {}, 0, 0, 0, 0
  local in_menu, resume_pending = false, false
  local function check_row(expected)
    for cell = 1, #expected do
      if vram:read(0x7138 + (cell - 1) * 32) ~= expected:byte(cell) then
        errors = errors + 1
      end
    end
    labels = labels + 1
  end
  taps.menu = mem:install_write_tap(0x105f80, 0x105f81, 'turbo-menu-state', function(_, data, mask)
    if mask & 0x00ff == 0 then return end
    if data & 0xff == 1 then
      in_menu = true
      transitions = transitions + 1
      for i = 0, 21 do before[i] = vram:read(0x7138 + i * 32) end
      local f = h.frame()
      local standard, turbo = ' >STANDARD<    TURBO  ', '  STANDARD    >TURBO< '
      h.at(f+10, function() check_row(standard) end)
      h.snap(f+11, os.getenv('OUT') .. '/speed-standard.png')
      input(f+16, 'Right', 5)
      h.at(f+27, function() check_row(turbo) end)
      h.snap(f+28, os.getenv('OUT') .. '/speed-turbo.png')
      if selection == 'normal' then
        input(f+32, 'Left', 5)
        h.at(f+41, function() check_row(standard) end)
      end
      input(f+46, 'A', 5)
    elseif mem:read_u8(0x105f81) == 1 then
      for i = 0, 21 do
        if vram:read(0x7138 + i * 32) ~= before[i] then errors = errors + 1 end
      end
      restored = restored + 1
      in_menu, resume_pending = false, true
    end
  end)
  taps.address = mem:install_write_tap(0x3c0000, 0x3c0001, 'turbo-resume-address', function()
    resume_pending = false
  end)
  taps.data = mem:install_write_tap(0x3c0002, 0x3c0003, 'turbo-fix-write', function()
    if resume_pending then
      errors = errors + 1
      resume_pending = false
    end
    if not in_menu then return end
    local offset = vram_address:read(0) - 0x7138
    writes = writes + 1
    if offset < 0 or offset >= 22 * 32 or offset % 32 ~= 0 or mem:read_u16(0x3c0006) < 0xf800 then
      errors = errors + 1
    end
  end)
  for player = 1, 2 do
    local x = 0x100002 + (player - 1) * 0x100
    taps[player] = mem:install_write_tap(x, x + 1, 'turbo-native-delta', function(_, data, mask)
      if mask ~= 0xffff or not active() then return end
      local pc = cpu.state.CURPC.value
      if pc ~= native and pc ~= scaled then return end
      local velocity = cpu.state.D0.value & 0xffff
      if velocity >= 0x8000 then velocity = velocity - 0x10000 end
      local extra = math.abs(velocity) // 8
      if velocity < 0 then extra = -extra end
      local proposed = mem:read_u16(x) + velocity + (pc == scaled and extra or 0)
      if data ~= (proposed & 0xffff) then errors = errors + 1 end
      if pc == scaled and extra ~= 0 then faster[player] = faster[player] + 1 end
      if pc == native and velocity ~= 0 then unbiased[player] = unbiased[player] + 1 end
    end)
  end
  local stop = emu.add_machine_stop_notifier(function()
    print(('TURBO_NATIVE flag=%02x standard=%d,%d scaled=%d,%d errors=%d'):format(
      mem:read_u8(0x105f80), unbiased[1], unbiased[2], faster[1], faster[2], errors))
    print(('TURBO_MENU opened=%d labels=%d restored=%d writes=%d'):format(transitions, labels, restored, writes))
  end)
  _G.whpr_turbo_native_probe = {taps, stop}
end

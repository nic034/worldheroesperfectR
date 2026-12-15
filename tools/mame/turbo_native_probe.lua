-- Drive the visible speed menu and observe native X writes.
return function(h, active)
  local mem, cpu = h.mem, h.cpu
  local native = assert(tonumber(os.getenv('WHPR_TURBO_NATIVE_PC'), 16))
  local scaled = assert(tonumber(os.getenv('WHPR_TURBO_SCALED_PC'), 16))
  local recovery = tonumber(os.getenv('WHPR_TURBO_RECOVERY_PC') or '', 16)
  local recovery_scaled = tonumber(os.getenv('WHPR_TURBO_RECOVERY_SCALED_PC') or '', 16)
  local taps, unbiased, faster, errors = {}, {0, 0}, {0, 0}, 0
  local native_dash, scaled_dash = {0, 0}, {0, 0}
  local recovered = {0, 0}
  local recoveries = {[0x7b022] = 22, [0xb16c0] = 15, [0xb1874] = 25}
  local spritegen = h.m.devices[':spritegen']
  local vram = emu.item(spritegen.items['0/m_videoram'])
  local vram_address = emu.item(spritegen.items['0/m_vram_offset'])
  local selection = os.getenv('WHPR_NATIVE_TURBO')
  local timed_out, menu_start = 0, nil
  local start, columns, rows = 0x71f6, 10, 2
  local standard, turbo = '>STANDARD<  TURBO   ', ' STANDARD  >TURBO<  '
  assert(#standard == columns * rows and #turbo == #standard)
  local before, transitions, labels, restored, writes = {}, 0, 0, 0, 0
  local in_menu, resume_pending, before_mode = false, false, 0
  local function cell_address(index)
    return start + (index % columns) * 32 + index // columns
  end
  local function check_panel(expected)
    if not in_menu then errors = errors + 1 end
    for cell = 1, #expected do
      if vram:read(cell_address(cell - 1)) ~= expected:byte(cell) then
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
      local players = mem:read_u8(0x10b408) & 3
      local input = players == 2 and h.p2 or h.p1
      if players == 0 or mem:read_u8(0x10b073) & players ~= players then errors = errors + 1 end
      if mem:read_u8(0x105f02) ~= 0 then errors = errors + 1 end
      for i = 0, #standard - 1 do before[i] = vram:read(cell_address(i)) end
      local f = h.frame()
      menu_start = f
      h.at(f+10, function() check_panel(standard) end)
      h.snap(f+11, os.getenv('OUT') .. '/speed-standard.png')
      if selection == 'timeout' then return end
      local down_at = f+16
      if selection == 'p2' then
        assert(players == 3, 'P2 rejection requires versus')
        -- Hold J1's confirmation across entry, then try Down/A on J2 alone.
        local confirm = h.J1()['P1 A']
        confirm:set_value(1)
        h.at(f+12, function() confirm:set_value(0) end)
        h.p2(f+16, 'Down', 5)
        h.p2(f+22, 'A', 5)
        h.at(f+30, function() check_panel(standard) end)
        down_at = f+36
      end
      input(down_at, 'Down', 5)
      h.at(down_at+11, function() check_panel(turbo) end)
      h.snap(down_at+12, os.getenv('OUT') .. '/speed-turbo.png')
      if selection == 'normal' then
        input(down_at+16, 'Up', 5)
        h.at(down_at+25, function() check_panel(standard) end)
      end
      input(down_at+30, 'A', 5)
    elseif mem:read_u8(0x105f81) == 1 then
      for i = 0, #standard - 1 do
        if vram:read(cell_address(i)) ~= before[i] then errors = errors + 1 end
      end
      restored = restored + 1
      if selection == 'timeout' then
        local elapsed = h.frame() - menu_start
        if elapsed < 599 or elapsed > 604 or mem:read_u8(0x105f80) ~= 0 then errors = errors + 1 end
        timed_out = timed_out + 1
      end
      in_menu, resume_pending = false, true
    end
  end)
  taps.mode = mem:install_write_tap(0x10e204, 0x10e205, 'turbo-before-mode', function()
    if cpu.state.CURPC.value ~= 0x24220a then return end
    before_mode = before_mode + 1
    if in_menu or restored ~= before_mode then errors = errors + 1 end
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
    local offset = vram_address:read(0) - start
    writes = writes + 1
    if offset < 0 or offset >= columns * 32 or offset % 32 >= rows or mem:read_u16(0x3c0006) < 0xf800 then
      errors = errors + 1
    end
  end)
  for player = 1, 2 do
    local x = 0x100002 + (player - 1) * 0x100
    if recovery then
      local duration = x - 2 + 0x60e0
      taps['recovery' .. player] = mem:install_write_tap(duration, duration + 1, 'turbo-recovery', function(_, data, mask)
        if mask & 0xff00 == 0 or not active() then return end
        local pc = cpu.state.CURPC.value
        if pc ~= recovery and pc ~= recovery_scaled then return end
        local original, written = cpu.state.D0.value & 0xff, (data >> 8) & 0xff
        if pc == recovery_scaled then
          recovered[player] = recovered[player] + 1
          if mem:read_u8(0x105f80) ~= 0xa5 or recoveries[cpu.state.A0.value] ~= original
              or written ~= original - 2 then errors = errors + 1 end
        elseif written ~= original then
          errors = errors + 1
        end
      end)
    end
    taps[player] = mem:install_write_tap(x, x + 1, 'turbo-native-delta', function(_, data, mask)
      if mask ~= 0xffff or not active() then return end
      local pc = cpu.state.CURPC.value
      if pc ~= native and pc ~= scaled and not h.native_x_write(pc) then return end
      local velocity = cpu.state.D0.value & 0xffff
      if velocity >= 0x8000 then velocity = velocity - 0x10000 end
      local extra = math.abs(velocity) // 8
      if velocity < 0 then extra = -extra end
      local proposed = mem:read_u16(x) + velocity + (pc == scaled and extra or 0)
      if data ~= (proposed & 0xffff) then errors = errors + 1 end
      local player_ram = x - 2
      local pose = (mem:read_u16(player_ram + 0x60da) - mem:read_u16(player_ram + 0x64)) & 0xffff
      local walking = pose == 9 or pose == 10
      local dashing = pose == 12 or pose == 13
      if pc == scaled then
        if not (walking or dashing) or mem:read_u8(0x105f80) ~= 0xa5
          or mem:read_u8(0x10b005) == 0x15 then errors = errors + 1 end
        if walking and extra ~= 0 then faster[player] = faster[player] + 1 end
        if dashing and extra ~= 0 then scaled_dash[player] = scaled_dash[player] + 1 end
      elseif velocity ~= 0 then
        if walking then unbiased[player] = unbiased[player] + 1 end
        if dashing then native_dash[player] = native_dash[player] + 1 end
      end
    end)
  end
  local stop = emu.add_machine_stop_notifier(function()
    print(('TURBO_NATIVE flag=%02x standard=%d,%d scaled=%d,%d errors=%d'):format(
      mem:read_u8(0x105f80), unbiased[1], unbiased[2], faster[1], faster[2], errors))
    print(('TURBO_MENU opened=%d labels=%d restored=%d writes=%d mode_select=%d'):format(
      transitions, labels, restored, writes, before_mode))
    print(('TURBO_DASH native=%d,%d scaled=%d,%d'):format(
      native_dash[1], native_dash[2], scaled_dash[1], scaled_dash[2]))
    if selection == 'timeout' then print('TURBO_TIMEOUT count=' .. timed_out) end
    if recovery then print(('TURBO_RECOVERY scaled=%d,%d'):format(recovered[1], recovered[2])) end
  end)
  _G.whpr_turbo_native_probe = {taps, stop}
end

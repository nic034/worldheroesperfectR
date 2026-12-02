-- Verify the actual sound commands sent to the Z80 during MODE SELECT.
return function(h)
  local mem = h.mem
  local duo = os.getenv('WHPR_MODE_SOUND') == 'duo'
  local entry, players, mode, choice
  local cursor, confirm = {}, 0

  if not h.aes then h.coin(480); h.coin(540) end
  for k = 0, 8 do h.start1(500 + k * 60, 8) end
  if duo then h.start2(1000, 8); h.start2(1060, 8) end
  for k = 0, 24 do
    local f = 1100 + k * 40
    h.at(f, function() if not entry then h.p1(f + 1, 'A', 8) end end)
    if duo then h.at(f + 20, function() if not entry then h.p2(f + 21, 'A', 8) end end) end
  end

  local function navigate(input, f)
    input(f + 38, 'Left', 12)    -- already selected
    input(f + 60, 'Right', 24)
    input(f + 108, 'Right', 16)  -- still selected, after release
    input(f + 150, 'Left', 20)
    input(f + 197, 'Right', 18)
    input(f + 245, 'A', 8)
  end

  local taps = {}
  taps[1] = mem:install_write_tap(0x10e204, 0x10e205, 'selector_entry', function()
    if entry or h.cpu.state.CURPC.value ~= 0x24220a then return end
    entry, players = h.frame(), mem:read_u8(0x10b408)
    navigate(h.p1, entry)
    if duo then navigate(h.p2, entry + 11) end
  end)
  taps[2] = mem:install_write_tap(0x320000, 0x320001, 'sound_commands', function(_, data, mask)
    if not entry or mode or mask & 0xff00 == 0 then return end
    local command = data >> 8
    if command == 0xee then cursor[#cursor + 1] = h.frame() - entry end
    if command == 0xec then confirm = confirm + 1 end
  end)
  emu.register_frame_done(function()
    if entry and not mode and mem:read_u32(0x24220a) ~= 0x422e6204 then
      mode, choice = mem:read_u8(0x105f00), mem:read_u8(0x105f01)
    end
  end)
  _G.whpr_mode_sound_taps = taps

  h.at(3600, function()
    local expected = duo and 2 or 1
    local ok = players == (duo and 3 or 1) and mode == 1 and choice == (duo and 3 or 1)
      and #cursor == expected * 3 and confirm == expected
    local windows = {}
    for _, offset in ipairs(duo and {0, 11} or {0}) do
      for _, frame in ipairs({60, 150, 197}) do windows[#windows + 1] = frame + offset end
    end
    table.sort(windows)
    for i, frame in ipairs(windows) do
      ok = ok and cursor[i] and cursor[i] >= frame and cursor[i] <= frame + 5
    end
    print(string.format('MODE_SOUND players=%s mode=%s choice=%s cursor=%d confirm=%d frames=%s', tostring(players),
      tostring(mode), tostring(choice), #cursor, confirm, table.concat(cursor, ',')))
    print('WHPR_RESULT mode_sound ' .. (ok and 'PASS' or 'FAIL'))
  end)
  h.exit(3601)
end

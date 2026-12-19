-- Issue #7: require the complete DM -> Continue -> character -> mode -> DM route.
-- This is an accelerated scenario, not a natural-play or colour-correctness test.
-- The only game-state writes are the four documented defeat-setup writes also
-- used by crom_deathmatch.lua. PC, bank latches and interrupt state are untouched.
return function(h)
  local name = assert(os.getenv('WHPR_HW_CASE'))
  assert(name == 'continue_solo' or name == 'continue_versus', name)
  local versus = name == 'continue_versus'
  local speed_preview = (os.getenv('WHPR_NATIVE_TURBO') or '') ~= ''
  local speed_menu_seen = false
  local limit = tonumber(os.getenv('WHPR_HW_CONTINUE_LIMIT_F')) or 12000
  assert(limit >= 1000 and limit % 1 == 0, 'invalid Continue frame limit')
  local capture_dir = os.getenv('WHPR_HW_CAPTURE_DIR')
  local mem = h.mem
  local phase, phase_at, finished = 'boot', 0, false
  local cursors, modes, fight_frames, second_frames = 0, 0, 0, 0
  local defeated, continued, resumed = false, false, false
  local cursor_tap, mode_tap, bank_tap, stop_notifier
  local handles = {}
  h.whpr_continue_handles = handles
  local pending_open, selector_closed = false, false
  local requested_players = versus and 3 or 1
  local continue_from_vs = false
  local last_start, last_confirm = -1000, -1000

  local function value(a) return mem:read_u8(a) end
  local fix_vram = emu.item(h.m.devices[':spritegen'].items['0/m_videoram'])
  local continue_letters = {0x7543, 0x754f, 0x754e, 0x7554, 0x7549, 0x754e, 0x7555, 0x7545}
  local function versus_continue_visible()
    -- In versus, the defeated P1's Continue prompt overlays the VS screen
    -- (state 1), while P2 remains active. Require the actual FIX lettering.
    if not versus or value(0x10b004) ~= 1 or value(0x10b408) ~= 2
      or value(0x105f00) ~= 1 then return false end
    for i, word in ipairs(continue_letters) do
      if fix_vram:read(0x70e3 + (i - 1) * 0x20) ~= word then return false end
    end
    return true
  end
  local function mark(event)
    print(string.format('CONTINUE_EVENT case=%s event=%s frame=%d phase=%d stage=%02x dmact=%d rasok=%d pc=%06x sr=%04x players=%d',
      name, event, h.frame(), value(0x10b004), value(0x10b005), value(0x105f02), value(0x105f0d),
      h.cpu.state.CURPC.value, h.cpu.state.SR.value, value(0x10b408)))
  end
  local function enter(next_phase)
    phase, phase_at = next_phase, h.frame()
    mark(next_phase)
    if h.on_continue_phase then h.on_continue_phase(next_phase) end
  end
  local function finish(reason, stopping)
    if finished then return end
    finished = true
    local pass = reason == nil and cursors == 2 and modes == 2 and defeated
      and continued and resumed and second_frames >= 120
    print(string.format('CONTINUE_COVERAGE case=%s cursors=%d modes=%d first_fight_frames=%d second_fight_frames=%d accelerated=%s continue_seen=%s returned=%s',
      name, cursors, modes, fight_frames, second_frames, tostring(defeated), tostring(continued), tostring(resumed)))
    if not pass then print('CONTINUE_NOT_OBSERVED ' .. (reason or 'incomplete ordered route')) end
    print('WHPR_RESULT ' .. name .. ' ' .. (pass and 'PASS' or 'FAIL'))
    if not stopping then h.m:exit() end
  end

  local function capture(tag)
    if not capture_dir or capture_dir == '' or finished then return end
    local vram = emu.item(h.m.devices[':spritegen'].items['0/m_videoram'])
    local root = h.m.devices[':']
    local items = root and root.items or {}
    local function state(name)
      local index = items['0/' .. name]
      return index and tostring(emu.item(index):read(0)) or 'unavailable'
    end
    local file = assert(io.open(capture_dir .. '/' .. tag .. '.txt', 'wb'))
    assert(file:write(string.format('frame=%d DMACT=%d RASOK=%d phase=%d stage=%02x palette_base=%s shadow=%s\n',
      h.frame(), value(0x105f02), value(0x105f0d), value(0x10b004), value(0x10b005),
      state('m_palette_bank'), state('m_screen_shadow'))))
    for a = 0x7000, 0x74ff do assert(file:write(string.format('FIX %04x %04x\n', a, vram:read(a)))) end
    for a = 0, 0x1ffe, 2 do
      assert(file:write(string.format('PAL %04x %04x\n', a // 2, mem:read_u16(0x400000 + a))))
    end
    -- SCB2/3/4 retain zoom, Y/height/link and X for each strip. SCB1
    -- retains tiles and attributes (including palette) of active strips.
    local height = 0
    for strip = 0, 380 do
      local zoom, control, x = vram:read(0x8000 + strip), vram:read(0x8200 + strip), vram:read(0x8400 + strip)
      assert(file:write(string.format('SCB234 %03x %04x %04x %04x\n', strip, zoom, control, x)))
      if control & 0x40 == 0 then height = math.min(control & 0x3f, 32) end
      for row = 0, height - 1 do
        local a = 64 * strip + 2 * row
        assert(file:write(string.format('SCB1 %03x %02x %04x %04x\n', strip, row, vram:read(a), vram:read(a + 1))))
      end
    end
    for a = 0x8600, 0x86ff do assert(file:write(string.format('SPRITE_LIST %04x %04x\n', a, vram:read(a)))) end
    assert(file:write('END WHPR CAPTURE\n'))
    assert(file:close())
    local err = h.m.screens[':screen']:snapshot(capture_dir .. '/' .. tag .. '.png')
    assert(not err, tostring(err))
    mark('capture_' .. tag)
  end

  local function select_character(next_phase, tag)
    speed_menu_seen = false
    enter(next_phase)
    h.at(h.frame() + 90, function()
      if phase == next_phase then capture(tag) end
    end)
  end

  local function select_mode()
    if not pending_open then finish('mode entry without observed bank-1 selection'); return end
    modes = modes + 1
    selector_closed = false
    if value(0x10b408) ~= requested_players then finish('wrong player count at mode entry'); return end
    enter(modes == 1 and 'mode_first' or 'mode_return')
    local f, index = h.frame(), modes
    local max_cursor_checks = 5
    local function check_cursors(attempt)
      if finished or not pending_open or modes ~= index then return end
      local raw_choices, players = value(0x10c555), value(0x10b408)
      local choices = raw_choices & requested_players
      print(string.format('CONTINUE_MODE_CURSOR case=%s index=%d attempt=%d frame=%d choices=%02x requested=%02x raw=%02x players=%d',
        name, index, attempt, h.frame(), choices, requested_players, raw_choices, players))
      if players ~= requested_players then finish('wrong player count during mode selection'); return end
      if choices == requested_players then
        h.p1(h.frame() + 3, 'A', 8)
        if versus then h.p2(h.frame() + 13, 'A', 8) end
      elseif attempt == max_cursor_checks then
        finish('Death Match cursor not reached for every active player')
      else
        local retry = h.frame() + 5
        if choices & 1 == 0 then h.p1(retry, 'Right', 8) end
        if versus and choices & 2 == 0 then h.p2(retry, 'Right', 8) end
        h.at(retry + 30, function() check_cursors(attempt + 1) end)
      end
    end
    if speed_preview then
      -- Cursor objects can become active on different frames after the speed
      -- panel closes. The initial holds end before the first retry.
      h.p1(f + 60, 'Right', 54)
      if versus then h.p2(f + 65, 'Right', 49) end
    else
      h.p1(f + 60, 'Right', 8)
      if versus then h.p2(f + 60, 'Right', 8) end
    end
    h.at(f + 112, function() check_cursors(1) end)
    h.at(f + 80, function()
      if modes == index and pending_open and (phase == 'mode_first' or phase == 'mode_return') then
        capture(index == 1 and 'mode-before-continue' or 'mode-after-continue')
      end
    end)
  end

  -- Install before the observer arms at frame 500. Adding taps changes MAME's
  -- handler map and must not introduce an unobserved post-arm interval.
  h.at(400, function()
    bank_tap = mem:install_write_tap(0x2ffff0, 0x2ffff1, 'hardware_continue_bank', function(_, data, mask)
      local pc = h.cpu.state.CURPC.value
      if finished or mask ~= 0xffff or pc < 0x4d76c or pc >= 0x4d7a6 then return end
      if data == 1 and (phase == 'characters_first' or phase == 'characters_return') then
        pending_open = true
      elseif data == 0 and pending_open and (phase == 'mode_first' or phase == 'mode_return') then
        pending_open, selector_closed = false, true
        mark('mode_exit')
      end
    end)
    cursor_tap = mem:install_write_tap(0x10b076, 0x10b077, 'hardware_continue_cursor', function(_, data, mask)
      if finished or mask ~= 0xffff or data ~= 0x027f or h.cpu.state.CURPC.value ~= 0x1d732 then return end
      if phase == 'boot' then
        cursors = 1
        select_character('characters_first', 'player-before-continue')
      elseif phase == 'continue' then
        cursors = cursors + 1
        resumed = true
        select_character('characters_return', 'player-after-continue')
      end
    end)
    mode_tap = mem:install_write_tap(0x10e204, 0x10e205, 'hardware_continue_mode', function(_, _, mask)
      -- The selector's first instruction clears this byte via the high lane.
      if finished or (mask & 0xff00) == 0 or h.cpu.state.CURPC.value ~= 0x24220a then return end
      if phase == 'characters_first' or phase == 'characters_return' then select_mode()
      elseif phase ~= 'mode_first' and phase ~= 'mode_return' then
        finish('mode entry without the required character-selection event')
      end
    end)
    handles.bank, handles.cursor, handles.mode = bank_tap, cursor_tap, mode_tap
  end)

  emu.register_frame_done(function()
    if finished then return end
    local f = h.frame()
    if speed_preview and value(0x105f81) == 1 then speed_menu_seen = true end
    if f >= limit then finish('frame deadline in ' .. phase); return end
    if f < 500 then return end
    if phase == 'boot' and value(0x10b408) == requested_players and f - last_confirm >= 45 then
      -- AES can wait indefinitely at Level Select before drawing a cursor.
      last_confirm = f
      h.p1(f + 1, 'A', 8)
      if versus then h.p2(f + 10, 'A', 8) end
    elseif phase == 'boot' and f - last_start >= 180 then
      last_start = f
      if not h.aes then h.coin(f + 1); if versus then h.coin(f + 14) end end
      h.start1(f + 30, 8)
      if versus then h.start2(f + 60, 8) end
    elseif (phase == 'characters_first' or phase == 'characters_return') and f - last_confirm >= 45
      and not speed_menu_seen then
      last_confirm = f
      h.p1(f + 1, 'A', 8)
      if versus then
        if phase == 'characters_return' and value(0x10b408) == 1 then
          if not h.aes then h.coin(f + 2) end
          h.start2(f + 9, 8)
        end
        -- A queued during character select can land after MODE SELECT opens
        -- and confirm Normal before J2's Death Match direction is processed.
        local character_phase = phase
        h.at(f + 25, function()
          if phase == character_phase then h.p2(h.frame() + 1, 'A', 8) end
        end)
      end
    elseif phase == 'continue' and f - phase_at >= 30 and f - last_start >= 120 then
      -- No Continue input before an actual Continue phase has been observed.
      last_start = f
      if not h.aes then h.coin(f + 1); if versus and not continue_from_vs then h.coin(f + 14) end end
      h.start1(f + 20, 8)
      if versus and not continue_from_vs then h.start2(f + 20, 8) end
    end

    local bank, state = value(0x105f02), value(0x10b004)
    local life = value(0x10600c)
    local fighting = selector_closed and state == 2 and bank >= 2 and bank <= 6 and value(0x105f00) == 1
      and value(0x10c120) == 0 and life > 0 and life < 255
    if (phase == 'mode_first' or phase == 'fight_first') and fighting then
      if phase == 'mode_first' then enter('fight_first') end
      fight_frames = fight_frames + 1
      if fight_frames == 120 then
        -- Reuse the established card/Continue preparation of crom_deathmatch.lua.
        -- This accelerates the loss; it is recorded and never labelled natural play.
        mem:write_u32(0x106800, 0x00150000)
        mem:write_u8(0x10e216, 2)
        mem:write_u8(0x106026, 2)
        mem:write_u8(0x10600c, 0xff)
        defeated = true
        enter('wait_continue')
      end
    elseif phase == 'fight_first' then
      -- A flickering or interrupted fight must not accumulate isolated active
      -- frames until the scenario forces a loss and conceals the instability.
      fight_frames = 0
    elseif phase == 'wait_continue' and bank >= 2 and bank <= 6
      and (state == 9 or versus_continue_visible()) then
      continue_from_vs = state ~= 9
      continued = true
      enter('continue')
      capture('continue-screen')
    elseif (phase == 'mode_return' or phase == 'fight_return') and fighting then
      if phase == 'mode_return' then enter('fight_return') end
      second_frames = second_frames + 1
      if second_frames >= 120 then finish() end
    elseif phase == 'fight_return' then
      -- Demand 120 consecutive active frames after the second selector.
      second_frames = 0
    end
  end)
  stop_notifier = emu.add_machine_stop_notifier(function()
    if not finished then finish('machine stopped in ' .. phase, true) end
  end)
  handles.stop = stop_notifier
end

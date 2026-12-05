-- Observe SCB1 and capture the same landmarks in all four render variants.
return function(h)
  local mem = h.mem
  local dest = assert(os.getenv('WHPR_CROM_OUT'))
  local scripts = assert(os.getenv('WHPR_CROM_SCRIPTS'))
  local scenario = assert(os.getenv('WHPR_CROM_CASE'))
  local every = assert(tonumber(os.getenv('WHPR_CROM_SAMPLE')))
  local select_delay = tonumber(os.getenv('WHPR_CROM_SELECT_DELAY')) or 0
  local requested = assert(tonumber(os.getenv('S'), 16))
  local observer = h.m.devices[':spritegen']
  local vram = emu.item(observer.items['0/m_videoram'])
  local screen = h.m.screens[':screen']
  local played = scenario == 'arena' or scenario == 'card'
  local banks = {[0x15] = 2,[0x16] = 3,[0x17] = 4,[0x18] = 5,[0x19] = 6,[0x1a] = 7,[0x1b] = 6,[0x1c] = 2}
  local program = os.getenv('WHPR_CROM_PROGRAM')
  if os.getenv('WHPR_CROM_COMPACT') == '1' then
    banks[0x18], banks[0x19], banks[0x1a], banks[0x1b] = 4, 5, 6, 5
  end
  local audit = program and dofile(scripts .. '/backbit_windows.lua')(h, program, banks, dest)
  local sprites = program and dofile(scripts .. '/sprite_transitions.lua')(h, dest)
  local marks = {
    ['demarrage'] = {700}, ['personnages'] = {48}, ['mode-select'] = {3, 35, 80}, ['versus'] = {35, 75},
    ['intro'] = {96}, ['combat'] = {0, 24, 72, 144, 224, 288, 336}, ['compte'] = {24, 120}, ['resultat'] = {30},
    ['bonus'] = {24, 96}, ['continue'] = {100}, ['data-save'] = {72}, ['game-over'] = {160}, ['best-heroes'] = {20},
  }
  local capture_tags, seen, phase_seen = {}, {}, {}
  local cursor_at, mode_at, mode_exit, began, card_at, game_over, cage_min, cage_max
  local prior, finished, intro = '', false, false
  local trace = assert(io.open(dest .. '/placement.tsv', 'w'))
  trace:write('image\tphase\tarene\tbanque\tcamera_x\tvariante_decor\tjoueur1_x\tjoueur2_x\tsprites_actifs\tcontrole_scb234\n')

  local function read(addr) return mem:read_u8(addr) end
  local function scan(phase, frame)
    local inventory = seen[phase] or {}
    seen[phase] = inventory
    local height, active_sprites, placement = 0, 0, 2166136261
    for sprite = 0, 380 do
      local control = vram:read(0x8200 + sprite)
      if control & 0x40 == 0 then height = math.min(control & 0x3f, 32) end
      local zoom, x
      if height > 0 then
        zoom, x = vram:read(0x8000 + sprite), vram:read(0x8400 + sprite)
        active_sprites = active_sprites + 1
        placement = ((placement ~ sprite) * 16777619) & 0xffffffff
        placement = ((placement ~ zoom) * 16777619) & 0xffffffff
        placement = ((placement ~ control) * 16777619) & 0xffffffff
        placement = ((placement ~ x) * 16777619) & 0xffffffff
      end
      for row = 0, height - 1 do
        local address = 64 * sprite + 2 * row
        local attr = vram:read(address + 1)
        local tile = vram:read(address) | ((attr & 0xf0) << 12)
        local animation_mask = attr & 8 ~= 0 and 7 or attr & 4 ~= 0 and 3 or 0
        for i = 0, animation_mask do
          local frame_tile = (tile & ~animation_mask) + i
          local key = (frame_tile << 16) | attr
          local event = inventory[key]
          if event then
            event.last_frame = frame
            event.count = event.count + 1
          else
            inventory[key] = {first_frame = frame, last_frame = frame, sprite = sprite, row = row,
              zoom = zoom, y_height = control, x = x, count = 1}
          end
        end
      end
    end
    local camera = mem:read_u16(0x10b010)
    if camera >= 0x8000 then camera = camera - 0x10000 end
    if phase == 'combat' and requested == 0x1c and read(0x10b005) == requested then
      cage_min = math.min(cage_min or camera, camera)
      cage_max = math.max(cage_max or camera, camera)
    end
    trace:write(string.format('%d\t%s\t%02x\t%02x\t%d\t%04x\t%04x\t%04x\t%d\t%08x\n', frame, phase,
      read(0x10b005), read(0x105f02), camera, mem:read_u16(0x10824c), mem:read_u16(0x100002),
      mem:read_u16(0x100102), active_sprites, placement))
  end

  local function capture(tag)
    assert(not capture_tags[tag], tag)
    capture_tags[tag] = true
    local pixels, width, height = screen:pixels()
    assert(#pixels == 4 * width * height, 'unexpected MAME pixel format')
    local file = assert(io.open(dest .. '/' .. tag .. '.rgb', 'wb'))
    file:write(string.pack('>I2I2', width, height), pixels)
    file:close()
    assert(not screen:snapshot(dest .. '/' .. tag .. '.png'), tag)
  end

  local function active()
    return read(0x105f02) == banks[requested] and read(0x10b005) == requested and read(0x10b004) == 2
  end
  local trap_check
  if scenario == 'trap' then trap_check = dofile(scripts .. '/verify_traps.lua')(h, active) end
  local function finish()
    if finished then return end
    finished = true
    local errors = {}
    local function expect(ok, error) if not ok then errors[#errors + 1] = error end end
    if scenario == 'arena' or scenario == 'card' or scenario == 'trap' then
      for _, phase in ipairs({'mode-select','intro','combat'}) do expect(phase_seen[phase], phase) end
      expect(began and phase_seen['arene-attendue'], 'wrong arena or program bank')
      expect(phase_seen['deathmatch'], 'wrong mode')
    end
    if played then
      for _, phase in ipairs({'compte','resultat','bonus'}) do expect(phase_seen[phase], phase) end
      expect(capture_tags['bonus-096'], 'bonus sequence did not finish its observation window')
    end
    if scenario == 'toss' then expect(phase_seen['mode-select'], 'MODE SELECT missing') end
    if scenario == 'card' then
      for _, tag in ipairs({'data-save-072','game-over-160','best-heroes-020'}) do expect(capture_tags[tag], tag) end
    end
    if requested == 0x1c and played then
      print(string.format('CROM_CAGE min=%s max=%s', tostring(cage_min), tostring(cage_max)))
      expect(cage_min == 0 and cage_max == 0, 'cage horizontal camera moved')
    end
    if trap_check then trap_check(expect) end
    if audit then audit.finish(expect) end
    if sprites then sprites.finish() end
    for _, error in ipairs(errors) do print('CROM_ERROR ' .. error) end
    local file = assert(io.open(dest .. '/scb1.tsv', 'w'))
    file:write('phase\ttile\tattribut\tpalette\tpremiere_image\tderniere_image\tsprite\trangee\tscb2\tscb3\tscb4\toccurrences\n')
    local phases = {}
    for phase in pairs(seen) do phases[#phases + 1] = phase end
    table.sort(phases)
    for _, phase in ipairs(phases) do
      local entries = seen[phase]
      local keys = {}
      for key in pairs(entries) do keys[#keys + 1] = key end
      table.sort(keys)
      for _, key in ipairs(keys) do
        local e = entries[key]
        file:write(string.format('%s\t%05x\t%04x\t%02x\t%d\t%d\t%d\t%d\t%04x\t%04x\t%04x\t%d\n',
          phase, key >> 16, key & 0xffff, (key >> 8) & 0xff, e.first_frame, e.last_frame, e.sprite, e.row,
          e.zoom, e.y_height, e.x, e.count))
      end
    end
    file:close()
    trace:close()
    print('WHPR_CROM ' .. (#errors == 0 and 'PASS' or 'FAIL'))
    h.m:exit()
  end

  _G.whpr_crom_cursor = mem:install_write_tap(0x10b076, 0x10b077, 'crom-character-select', function(_, data)
    if not cursor_at and data == 0x027f and h.cpu.state.CURPC.value == 0x1d732 then cursor_at = h.frame() end
  end)
  if not h.aes then h.coin(480); h.coin(580) end
  if played then
    for k = 0, 8 do h.start1(500 + k * 60, 8) end
    local last_confirm = audit and 45 or 19
    for k = 0, last_confirm do
      local f = 1100 + k * 40
      h.at(f, function() if not mode_at then h.p1(f + 1, 'A', 8) end end)
    end
    if audit then
      -- A cold MVS session can still be in the attract loop on the first input sequence.
      for f = 1120, 2800, 120 do
        h.at(f, function()
          if mode_at or read(0x10b408) & 1 ~= 0 then return end
          if not h.aes then h.coin(f + 1) end
          h.start1(f + 25, 8)
        end)
      end
    else
      for f = 400, 2700, 25 do
        h.at(f, function() mem:write_u8(0x105f7e, 0xa5); mem:write_u8(0x105f7f, requested) end)
      end
    end
  else
    h.exit = function(frame) h.at(frame, finish) end
    h.snap = function() end
    dofile(scripts .. (scenario == 'trap' and '/stgtrap.lua' or '/toss.lua'))(h)
  end

  local phases = {}
  emu.register_frame_done(function()
    if finished then return end
    local f = h.frame()
    local mode_bank = mem:read_u32(0x24220a) == 0x422e6204
    if mode_bank and not mode_at then
      mode_at = f
      if played then
        h.p1(f + 90, 'Right', 8)
        h.p1(f + 125 + select_delay, 'A', 8)
        if audit then
          h.at(f + 120 + select_delay, function()
            mem:write_u8(0x105f7e, 0xa5)
            mem:write_u8(0x105f7f, requested)
          end)
        end
      end
    elseif mode_at and not mode_exit and not mode_bank then
      mode_exit = f
    end
    local state, bank, phase = read(0x10b004), read(0x105f02), 'demarrage'
    if mode_bank then
      phase = 'mode-select'
    elseif bank >= 2 and state == 2 then
      if active() then
        phase_seen['arene-attendue'] = true
        if read(0x105f00) == 1 then phase_seen['deathmatch'] = true end
      end
      if read(0x10c120) ~= 0 and not began then intro = true end
      if intro and not began and read(0x10c120) == 0 then
        began = f
        if played then
          if scenario == 'card' then
            h.at(f + 60, function()
              mem:write_u32(0x106800, 0x00150000); mem:write_u8(0x10e216, 2)
              mem:write_u8(0x106026, 2); mem:write_u8(0x10600c, 0xff)
            end)
          else
            h.p1(f + 10, 'Left', 110); h.p1(f + 25, 'Up', 5)
            h.p1(f + 140, 'Right', 140); h.p1(f + 170, 'Up', 5)
            h.p1(f + 255, 'B', 6); h.p1(f + 304, 'C', 6)
            h.at(f + 352, function() mem:write_u8(0x106126, 2); mem:write_u8(0x10610c, 0xff) end)
          end
        end
      end
      local outcome = read(0x10c1da)
      if outcome >= 3 and read(0x105f72) ~= 0 then phase = 'bonus'
      elseif outcome >= 3 then phase = 'resultat'
      elseif read(0x105f06) == 0xfe then phase = 'compte'
      elseif began then phase = 'combat'
      else phase = 'intro' end
    elseif scenario == 'card' and began and state == 9 then
      phase = bank == 0 and 'data-save' or 'continue'
      if bank == 0 and not card_at then card_at = f end
    elseif scenario == 'card' and card_at and state == 5 then
      game_over = game_over or f
      phase = f - game_over >= 300 and 'best-heroes' or 'game-over'
    elseif mode_exit then phase = 'versus'
    elseif cursor_at then phase = 'personnages' end
    phases[phase] = phases[phase] or f
    phase_seen[phase] = true
    if audit then audit.frame(phase, mode_at ~= nil) end
    if sprites then sprites.frame(phase) end
    local age = f - phases[phase]
    local sampled = false
    for _, watch in ipairs(marks[phase]) do
      if age == watch then
        capture(string.format('%s-%03d', phase, age))
        sampled = true
      end
    end
    if phase ~= 'demarrage' and (f % every == 0 or sampled or phase ~= prior) then scan(phase, f) end
    prior = phase
    if scenario == 'arena' and phases['bonus'] and f == phases['bonus'] + 120
      or scenario == 'card' and game_over and f == game_over + 370 or f >= (scenario == 'card' and 9700 or 6100) then
      finish()
    end
  end)
end

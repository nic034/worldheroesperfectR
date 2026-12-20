-- Diagnostic only: start a game using P2 Start, without any P1 input or RAM
-- mutation, and observe whether native solo P2 combat exists.
return function(h)
  local mem = h.mem
  local limit = tonumber(os.getenv('WHPR_P2_LIMIT') or '6000')
  local output = assert(os.getenv('WHPR_P2_OUT'))
  local coin_count = tonumber(os.getenv('WHPR_P2_COINS') or '6')
  local coin_side = tonumber(os.getenv('WHPR_P2_COIN_SIDE') or '1')
  assert(coin_count >= 0 and coin_count <= 6)
  assert(coin_side == 1 or coin_side == 2)
  local prior_state, prior_players = -1, -1
  local combat_start, combat_players, combat_mode = nil, nil, nil
  local stopped, exception_seen = false, false
  local counts = {}
  local source = debug.getinfo(1, 'S').source:sub(2)
  local directory = source:match('^(.*[/\\])') or ''
  local exceptions = dofile(directory .. 'hardware_exceptions.lua')(h,
    function(code, fields, state)
      if code == 'OBSERVER_ERROR' or code:match('^CPU_') then
        exception_seen = true
        print(string.format('WHPR_P2_EVENT exception frame=%d code=%s pc=%06x',
          h.frame(), code, state.pc or 0))
      end
    end, counts)

  if not h.aes then
    local frames = {480, 520, 560, 600, 900, 1200}
    for index = 1, coin_count do
      if coin_side == 1 then h.coin(frames[index])
      else h.hold(frames[index], ':AUDIO_COIN', 'Coin 2', 4) end
    end
  end
  for index = 0, 10 do
    local frame = 500 + index * 80
    h.at(frame, function()
      if mem:read_u8(0x10b408) == 0 then h.start2(frame + 1, 8) end
    end)
    h.at(frame + 15, function()
      print(string.format('WHPR_P2_EVENT start_check frame=%d request=%02x credit1=%02x credit2=%02x players=%d',
        h.frame(), mem:read_u8(0x10fdb4), mem:read_u8(0x10fdb6),
        mem:read_u8(0x10fdb7), mem:read_u8(0x10b408)))
    end)
  end
  for index = 0, 55 do
    local frame = 1100 + index * 40
    h.at(frame, function()
      if mem:read_u8(0x10b408) == 2 and mem:read_u8(0x10b004) ~= 2 then
        h.p2(frame + 1, 'A', 8)
      end
    end)
  end

  local function finish(reason)
    if stopped then return end
    stopped = true
    local summary = exceptions.finish()
    if not summary.healthy or counts.cpu_exceptions ~= 0 or exception_seen then
      reason = 'native_exception'
    end
    local classification = combat_start and combat_players == 2 and combat_mode == 0
      and 'solo_p2_normal' or combat_start and 'other_combat' or 'no_combat'
    h.m.screens[':screen']:snapshot(output .. '/final-screen.png')
    print(string.format('WHPR_P2_RESULT classification=%s frame=%d combat_start=%d players=%d mode=%d reason=%s',
      classification, h.frame(), combat_start or 0, combat_players or 0,
      combat_mode or -1, reason or 'none'))
    h.m:exit()
  end
  emu.register_frame_done(function()
    if stopped then return end
    local frame = h.frame()
    if frame % 60 == 0 then exceptions.sample() end
    if exception_seen then finish('native_exception'); return end
    local state, players = mem:read_u8(0x10b004), mem:read_u8(0x10b408)
    if state ~= prior_state or players ~= prior_players then
      prior_state, prior_players = state, players
      print(string.format('WHPR_P2_EVENT phase frame=%d state=%d players=%d mode=%d bank=%d cursor1=%d cursor2=%d',
        frame, state, players, mem:read_u8(0x105f00), mem:read_u8(0x105f02),
        mem:read_u8(0x10b070), mem:read_u8(0x10b071)))
    end
    if not combat_start and frame > 1000 and state == 2 and players > 0 and
        mem:read_u8(0x10c120) == 0 and mem:read_u8(0x10610c) > 0 and
        mem:read_u8(0x10610c) < 255 then
      combat_start, combat_players, combat_mode = frame, players, mem:read_u8(0x105f00)
      print(string.format('WHPR_P2_EVENT combat frame=%d state=%d players=%d mode=%d p1=%d p2=%d life1=%d life2=%d',
        frame, state, players, combat_mode, mem:read_u8(0x106004), mem:read_u8(0x106104),
        mem:read_u8(0x10600c), mem:read_u8(0x10610c)))
      h.m.screens[':screen']:snapshot(output .. '/combat.png')
    end
    if combat_start and frame >= combat_start + 180 then finish(nil); return end
    if frame >= limit then finish('frame_limit') end
  end)
end

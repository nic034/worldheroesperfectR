-- Accelerated full solo-P2 Normal Game campaign (AES). The native P2 roster
-- selection, fight routing, ending, credits, Game Over and title are observed.
-- A P1 life sentinel after 120 live frames advances each round; natural combat
-- is outside this scope. A native 68000 exception observer is required.
return function(h)
  assert(h.aes, 'P2 solo route was only observed on AES')
  local mem, joy = h.mem, h.J2()
  local target = assert(tonumber(os.getenv('WHPR_NORMAL_FIGHTER')), 'fighter required')
  local limit = assert(tonumber(os.getenv('WHPR_NORMAL_LIMIT') or '60000'))
  local output = assert(os.getenv('WHPR_NORMAL_OUT'), 'output directory required')
  assert(target >= 1 and target <= 19 and limit >= 45000)
  local handles = {}
  h.normal_campaign_handles = handles
  local cursor_ready, character_confirmed, mode_ready, next_move = 0, false, 0, 0
  local previous_lock, rounds, results, active, forced = 0xff, 0, 0, 0, false
  local current_opponent, previous_result, final_win, finished = nil, 0, 0, false
  local ending_start, ending_frames, game_over_start, game_over_frames = 0, 0, 0, 0
  local state15_seen, title_start, reset_seen, exception_seen = false, 0, false, false
  local regular_opponents, regular_stages, regular_seen, stage_seen, shots = {}, {}, {}, {}, {}
  local directions = {'Up', 'Down', 'Left', 'Right'}
  local rows = {0x1e462, 0x1e476, 0x1e48a, 0x1e49e}
  -- Native fixed P1 fallback table at 0x1118E when selected Zeus would meet
  -- Zeus at the eleventh opponent; keyed by RAM $305D(a6) & 7.
  local zeus_substitutes = {[0]=6, [1]=2, [2]=2, [3]=7,
                            [4]=7, [5]=6, [6]=11, [7]=7}
  local counts = {}
  local selected_addr, enemy_addr = 0x106104, 0x106004
  local selected_life, enemy_life = 0x10610c, 0x10600c

  local function event(tag, details)
    print(string.format('WHPR_NORMAL_EVENT event=%s frame=%d %s', tag, h.frame(), details or ''))
  end
  local function snapshot(tag)
    if shots[tag] then return end
    shots[tag] = true
    h.m.screens[':screen']:snapshot(string.format('%s/%s.png', output, tag))
    event('snapshot', 'tag=' .. tag)
  end
  local function release()
    for _, key in ipairs({'Left', 'Right', 'Up', 'A', 'B', 'C', 'D'}) do
      joy['P2 ' .. key]:set_value(0)
    end
  end
  local exception_source = debug.getinfo(1, 'S').source:sub(2)
  local exception_dir = exception_source:match('^(.*[/\\])') or ''
  local exceptions = dofile(exception_dir .. 'hardware_exceptions.lua')(h,
    function(code, fields, state, amount)
      if code == 'OBSERVER_ERROR' then
        exception_seen = true
        event('observer_error', 'reason=' .. tostring(fields and fields.reason or 'unknown'))
      elseif code:match('^CPU_') then
        exception_seen = true
        event('cpu_exception', string.format('code=%s pc=%06x count=%d',
          code, state.pc or 0, amount or 1))
      end
    end, counts)

  local function finish(reason)
    if finished then return end
    finished = true
    release()
    local summary = exceptions.finish()
    if not reason and (exception_seen or not summary.healthy or
        summary.observer_errors ~= 0 or counts.cpu_exceptions ~= 0 or
        not summary.startup_closed or summary.last_poll_frame < h.frame() - 1) then
      reason = 'exception_observer'
    end
    print(string.format('WHPR_NORMAL_RESULT %s fighter=%d rounds=%d results=%d opponents=%d ending_frames=%d game_over_frames=%d exception_count=%d reason=%s',
      reason and 'FAIL' or 'PASS', target, rounds, results, #regular_opponents,
      ending_frames, game_over_frames, counts.cpu_exceptions or -1, reason or 'none'))
    h.m:exit()
  end
  local function path(id)
    local queue, seen, index = {{id, {}}}, {[id] = true}, 1
    while index <= #queue do
      local node = queue[index]; index = index + 1
      if node[1] == target then return node[2] end
      for i, row in ipairs(rows) do
        local next_id = mem:read_u8(row + node[1])
        if next_id ~= 0 and not seen[next_id] then
          local steps = {table.unpack(node[2])}
          steps[#steps + 1] = directions[i]
          queue[#queue + 1] = {next_id, steps}
          seen[next_id] = true
        end
      end
    end
  end

  for k = 0, 8 do h.start2(500 + k * 60, 8) end
  for k = 0, 50 do
    local at = 1100 + k * 40
    h.at(at, function() if cursor_ready == 0 then h.p2(at + 1, 'A', 8) end end)
  end
  handles.cursor = mem:install_write_tap(0x10b070, 0x10b071, 'normal_p2_cursor', function()
    if cursor_ready == 0 and h.cpu.state.CURPC.value == 0x1e27c then
      local id = mem:read_u8(0x10b071)
      if id >= 1 and id <= 19 then
        cursor_ready = h.frame()
        event('cursor', 'id=' .. id .. ' pc=1e27c')
      end
    end
  end)
  handles.mode = mem:install_write_tap(0x10e204, 0x10e205, 'normal_mode', function()
    if mode_ready == 0 and h.cpu.state.CURPC.value == 0x24220a then
      mode_ready = h.frame()
      event('mode', 'fighter=' .. mem:read_u8(selected_addr))
      h.p2(mode_ready + 125, 'A', 8) -- default Normal Game, no mode movement
    end
  end)
  handles.reset = emu.add_machine_reset_notifier(function() reset_seen = true end)
  handles.state = mem:install_write_tap(0x10b004, 0x10b005, 'normal_state', function(_, data, mask)
    if final_win > 0 then
      event('state_write', string.format('pc=%06x data=%04x mask=%04x prior=%d',
        h.cpu.state.CURPC.value, data, mask, mem:read_u8(0x10b004)))
    end
  end)

  emu.register_frame_done(function()
    if finished then return end
    local f = h.frame()
    if f % 60 == 0 then exceptions.sample() end
    if exception_seen then finish('cpu_exception'); return end
    if reset_seen then finish('machine_reset'); return end
    if f >= limit then finish('frame_limit'); return end
    local state, bank, lock = mem:read_u8(0x10b004), mem:read_u8(0x105f02), mem:read_u8(0x10c120)
    local result, players = mem:read_u8(0x10c1da), mem:read_u8(0x10b408)
    if cursor_ready == 0 and mode_ready == 0 and state == 1 and players == 2 then
      local cursor = mem:read_u8(0x10b071)
      if cursor >= 1 and cursor <= 19 then
        cursor_ready = f
        event('cursor', 'id=' .. cursor .. ' sampled=1')
      end
    end
    if cursor_ready > 0 and not character_confirmed and f >= cursor_ready + 40 and f >= next_move then
      local id = mem:read_u8(0x10b071)
      if id == target then
        character_confirmed = true
        h.p2(f + 10, 'A', 8)
        event('character_confirm', 'id=' .. id)
      else
        local steps = path(id)
        if not steps or #steps == 0 then finish('character_unreachable'); return end
        h.p2(f + 1, steps[1], 3)
        next_move = f + 14
      end
    end
    if mode_ready == 0 or f < 1900 then return end
    local combat = state == 2 and bank == 0 and players == 2 and mem:read_u8(0x105f00) == 0
    if combat and lock == 0 and previous_lock ~= 0 and
        mem:read_u8(selected_life) > 0 and mem:read_u8(selected_life) < 255 then
      rounds, active, forced, previous_result = rounds + 1, 0, false, 0
      local fighter, opponent, stage = mem:read_u8(selected_addr), mem:read_u8(enemy_addr), mem:read_u8(0x10b005)
      local round_index = mem:read_u8(0x10c121)
      current_opponent = opponent
      event('round', string.format('number=%d selected_p2=%d cpu_p1=%d stage=%02x index=%d',
        rounds, fighter, opponent, stage, round_index))
      if fighter ~= target or rounds ~= results + 1 or rounds > 23 then finish('round_sequence'); return end
      if rounds <= 20 then
        local pair = (rounds + 1) // 2
        if stage > 9 or round_index ~= (rounds % 2 == 1 and 1 or 2) or opponent < 1 or opponent > 16 then
          finish('regular_route'); return
        end
        if rounds % 2 == 1 then
          if regular_seen[opponent] or stage_seen[stage] then finish('repeated_regular_opponent'); return end
          regular_seen[opponent] = true
          stage_seen[stage] = true
          regular_opponents[pair] = opponent
          regular_stages[pair] = stage
        elseif regular_opponents[pair] ~= opponent or regular_stages[pair] ~= stage then
          finish('changed_regular_opponent'); return
        end
      elseif rounds == 21 then
        local expected = 17
        if target == 17 then
          local index = mem:read_u8(0x10b05d) & 7
          expected = zeus_substitutes[index]
          event('zeus_substitution', string.format('index=%d expected=%d actual=%d',
            index, expected, opponent))
        end
        if stage ~= 0x0a or opponent ~= expected or round_index ~= 1 then
          finish('zeus_route'); return
        end
      else
        if stage ~= 0x0b or opponent ~= 18 or round_index ~= rounds - 21 then
          finish('neo_dio_route'); return
        end
      end
    end
    previous_lock = lock
    if combat and lock == 0 and rounds > results and result == 0 then
      active = active + 1
      local x1, x2 = mem:read_u16(0x100102), mem:read_u16(0x100002)
      joy['P2 Left']:set_value(x1 > x2 + 0x1000 and 1 or 0)
      joy['P2 Right']:set_value(x1 + 0x1000 < x2 and 1 or 0)
      joy['P2 A']:set_value(f % 11 < 4 and 1 or 0)
      joy['P2 B']:set_value(f % 17 < 4 and 1 or 0)
      joy['P2 C']:set_value(f % 19 < 5 and 1 or 0)
      joy['P2 D']:set_value(f % 37 < 4 and 1 or 0)
      if active >= 120 and not forced then
        mem:write_u8(enemy_life, 0xff)
        forced = true
        event('accelerated_ko', 'number=' .. rounds)
      end
    else release() end
    if result == 3 and previous_result < 3 and rounds > results then
      results = results + 1
      local loser = mem:read_u8(0x10c130)
      event('round_win', string.format('number=%d loser=%d opponent=%d stage=%02x',
        results, loser, current_opponent or 0, mem:read_u8(0x10b005)))
      if loser ~= 1 then finish('wrong_winner'); return end
      if results == 23 then
        if current_opponent ~= 18 then finish('wrong_final_opponent'); return end
        final_win = f
        event('final_boss_win', 'opponent=18')
      end
    end
    previous_result = result
    if final_win > 0 then
      if state == 7 and ending_start == 0 and f > final_win then
        ending_start = f
        local actor, p1, p2 = mem:read_u8(0x10c14e),
          mem:read_u8(0x106004), mem:read_u8(0x106104)
        event('ending_start', string.format('state=7 actor=%d p1=%d p2=%d', actor, p1, p2))
        if actor ~= 2 or p2 ~= target then finish('wrong_ending_actor'); return end
      end
      if ending_start > 0 and state == 7 then
        ending_frames = ending_frames + 1
        for _, offset in ipairs({120, 480, 5000, 8500}) do
          if f == ending_start + offset then snapshot('ending-' .. offset) end
        end
      end
      if state == 5 and ending_start > 0 and game_over_start == 0 then
        game_over_start = f
        event('game_over_start', 'state=5')
        snapshot('game-over-start')
      end
      if state == 5 and game_over_start > 0 then
        game_over_frames = game_over_frames + 1
        if f == game_over_start + 120 then snapshot('game-over-120') end
      end
      if state == 15 and game_over_start > 0 and not state15_seen then
        state15_seen = true
        event('title_transition', 'state=15')
      end
      if state == 0 and players == 0 and state15_seen and title_start == 0 then
        title_start = f
        event('title_return', 'state=0')
      end
      if title_start > 0 and f == title_start + 120 then
        snapshot('title-return')
        if rounds ~= 23 or results ~= 23 or #regular_opponents ~= 10 or
            ending_frames < 5000 or game_over_frames < 300 or
            not shots['ending-120'] or not shots['ending-480'] or
            not shots['ending-5000'] or
            (ending_frames > 8500 and not shots['ending-8500']) or
            not shots['game-over-start'] or not shots['game-over-120'] then
          finish('ending_sequence'); return
        end
        finish(nil); return
      end
      if f - final_win > 14000 then finish('ending_timeout'); return end
    elseif rounds > 0 and state == 0 and players == 0 then
      finish('premature_title_return'); return
    end
  end)
end

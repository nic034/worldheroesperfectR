-- Follow one selected fighter through consecutive Death Match wins.
-- The opponent is KO'd in RAM after 120 active frames. This qualifies native
-- campaign/ending progression, not natural combat or subjective art quality.
return function(h)
  local mem = h.mem
  local target = assert(tonumber(os.getenv('WHPR_CAMPAIGN_FIGHTER')), 'fighter required')
  local requested_index = tonumber(os.getenv('WHPR_LADDER_INDEX') or '2')
  local expected_first = tonumber(os.getenv('WHPR_FIRST_OPPONENT') or '6')
  local expected_stage = tonumber(os.getenv('WHPR_FIRST_STAGE') or '17',16)
  local expected_next = tonumber(os.getenv('WHPR_NEXT_OPPONENT') or '13')
  local first_live = tonumber(os.getenv('WHPR_FIRST_LIVE') or '120')
  local next_live = 0
  local route_reads = 0
  local wins_required = assert(tonumber(os.getenv('WHPR_CAMPAIGN_WINS') or '12'))
  local limit = assert(tonumber(os.getenv('WHPR_CAMPAIGN_LIMIT') or '40000'))
  assert(target >= 1 and target <= 19 and wins_required >= 2 and wins_required <= 12)
  local joy = h.J1()
  local handles = {}
  h.campaign_handles = handles
  local cursor_ready, character_confirmed, mode_ready, next_move = 0, false, 0, 0
  local previous_lock, pending_fight, fights, wins, active, result_frame = 0xff, nil, 0, 0, 0, 0
  local final_win, postfinal_title = 0, 0
  local ending_start, ending_frames, game_over_start, game_over_frames = 0, 0, 0, 0
  local state15_seen, stage1f_bank0, bank0_frame = false, false, 0
  local stage1f_write_seen, handoff_problem = false, nil
  local shots = {}
  local forced, reset_seen, finished = false, false, false
  local previous_phase = ''
  local directions = {'Up', 'Down', 'Left', 'Right'}
  local rows = {0x1e462, 0x1e476, 0x1e48a, 0x1e49e}
  -- First stage $1F write PCs measured by the pinned bank-0 Normal campaigns.
  local stage1f_pc = {0x211ec, 0x21780, 0x2acf4, 0x2acf4, 0x22ebe,
    0x237d0, 0x2419e, 0x2acf4, 0x2acf4, 0x25f64, 0x268fa, 0x26f9c,
    0x27a94, 0x2acf4, 0x28a54, 0x2920e, 0x2acf4, 0x296b8, 0x2a1e8}
  local bank0_signature = assert(os.getenv('WHPR_CAMPAIGN_BANK0_SIGNATURE'),
    'pinned bank-0 signature required')
  assert(bank0_signature:match('^%x%x%x%x:%x%x%x%x:%x%x%x%x:%x%x%x%x$'),
    'invalid bank-0 signature')
  local exception_source = debug.getinfo(1, 'S').source:sub(2)
  local exception_dir = exception_source:match('^(.*[/\\])') or ''
  local exception_seen, exception_counts = false, {}

  local function event(tag, details)
    print(string.format('WHPR_CAMPAIGN_EVENT event=%s frame=%d %s', tag, h.frame(), details or ''))
  end
  local exceptions = dofile(exception_dir .. 'hardware_exceptions.lua')(h,
    function(code, fields, state, amount)
      if code == 'OBSERVER_ERROR' or code:match('^CPU_') then
        exception_seen = true
        event('native_exception', string.format('code=%s pc=%06x count=%d vector=%s opcode=%s', code, state.pc or 0, amount or 1, tostring(fields and fields.vector), fields and fields.ir and string.format('%04x',fields.ir) or 'unknown'))
      end
    end, exception_counts)
  local function finish(reason)
    if finished then return end
    finished = true
    local summary = exceptions.finish()
    if exception_seen or not summary.healthy or
        summary.observer_errors ~= 0 or exception_counts.cpu_exceptions ~= 0 then
      reason = 'native_exception'
    end
    local status = reason == 'ending_not_qualified' and 'INCOMPLETE' or reason and 'FAIL' or 'PASS'
    print(string.format('WHPR_CAMPAIGN_RESULT %s fighter=%d fights=%d wins=%d target=%d reason=%s exceptions=%d ending_frames=%d game_over_frames=%d bank0_frame=%d',
      status, target, fights, wins, wins_required, reason or 'none',
      exception_counts.cpu_exceptions or -1, ending_frames, game_over_frames, bank0_frame))
    h.m:exit()
  end
  local function release()
    for _, key in ipairs({'Left', 'Right', 'Up', 'A', 'B', 'C', 'D'}) do
      joy['P1 ' .. key]:set_value(0)
    end
  end
  local function snapshot(tag)
    local directory = os.getenv('WHPR_CAMPAIGN_OUT')
    if not directory or directory == '' then return end
    if shots[tag] then return end
    shots[tag] = true
    h.m.screens[':screen']:snapshot(string.format('%s/%s.png', directory, tag))
    event('snapshot', 'tag=' .. tag)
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

  for k = 0, 8 do h.start1(500 + k * 60, 8) end
  if not h.aes then h.coin(480); h.coin(580) end
  for k = 0, 50 do
    local at = 1100 + k * 40
    h.at(at, function()
      if cursor_ready == 0 then h.p1(at + 1, 'A', 8) end
    end)
  end
  handles.ladder = mem:install_read_tap(0x10b05c, 0x10b05d, 'targeted-ladder', function(_,data,mask)
    local pc = h.cpu.state.CURPC.value
    if pc ~= 0x1105c or mask & 0x00ff == 0 then return end
    route_reads = route_reads + 1
    event('ladder_index',string.format('pc=%06x original=%d selected=%d read=%d', pc, data & 7, requested_index,route_reads))
    return (data & 0xfff8) | requested_index
  end)
  if os.getenv('WHPR_ZEUS_JANNE') == '1' then
    -- Keep native first opponent Rasputin (row 2), substitute the second
    -- ladder-table byte only with Janne, to reproduce the filmed pairing.
    handles.zeus_janne = mem:install_read_tap(0x1111e, 0x1111f, 'zeus-janne-route', function(_,data,mask)
      local pc = h.cpu.state.CURPC.value
      if pc == 0x11068 and mask & 0x00ff ~= 0 and route_reads == 2 then
        event('directed_next_opponent', string.format('pc=%06x original=%04x mask=%04x',pc,data,mask))
        return (data & 0xff00) | 5
      end
    end)
  end
  handles.transition = mem:install_write_tap(0x2ffff0, 0x2ffff1, 'targeted-bank-transition', function(_, data, mask)
    if fights < 1 or wins < 1 then return end
    local ptr=mem:read_u32(0x10eb0c)
    event('transition',string.format('pc=%06x next_bank=%d old_bank=%d stage=%02x classifier=%08x old_word=%04x opponent=%d', h.cpu.state.CURPC.value,data & 7,mem:read_u8(0x105f02),mem:read_u8(0x10b005),ptr,ptr>=0x200000 and ptr<0x2ffffe and mem:read_u16(ptr) or 0,mem:read_u8(0x106104)))
  end)
  handles.cursor = mem:install_write_tap(0x10b070, 0x10b071, 'campaign_cursor', function()
    if cursor_ready == 0 and h.cpu.state.CURPC.value == 0x1e1a6 then
      cursor_ready = h.frame()
      event('cursor', 'id=' .. mem:read_u8(0x10b070))
    end
  end)
  handles.mode = mem:install_write_tap(0x10e204, 0x10e205, 'campaign_mode', function()
    if mode_ready == 0 and h.cpu.state.CURPC.value == 0x24220a then
      mode_ready = h.frame()
      event('mode', 'fighter=' .. mem:read_u8(0x106004))
      h.p1(mode_ready + 90, 'Right', 8)
      h.p1(mode_ready + 125, 'A', 8)
    end
  end)
  handles.reset = emu.add_machine_reset_notifier(function()
    reset_seen = true
  end)
  handles.state = mem:install_write_tap(0x10b004, 0x10b005, 'campaign_state', function(_, data, mask)
    if final_win > 0 then
      local bank = mem:read_u8(0x105f02)
      event('state_write', string.format('pc=%06x data=%04x mask=%04x prior=%d bank=%d',
        h.cpu.state.CURPC.value, data, mask, mem:read_u8(0x10b004), bank))
      if not stage1f_write_seen and mask & 0x00ff ~= 0 and data & 0xff == 0x1f then
        stage1f_write_seen = true
        local mapped = {}
        for i = 0, 3 do
          mapped[#mapped + 1] = string.format('%04x', mem:read_u16(0x2f7a40 + 2*i))
        end
        local actual = table.concat(mapped, ':')
        local pc = h.cpu.state.CURPC.value
        local state, streak = mem:read_u8(0x10b004), mem:read_u8(0x10e216)
        if bank == 0 and actual == bank0_signature and
            pc == stage1f_pc[target] and state == 7 and streak == 12 then
          stage1f_bank0 = true
          event('stage1f_bank0', string.format('bank=0 pc=%06x mapped=%s streak=12 state=7',
            pc, actual))
        else
          handoff_problem = 'ending_handoff_mismatch'
          event('stage1f_handoff_mismatch', string.format(
            'bank=%d pc=%06x expected_pc=%06x mapped=%s expected_mapped=%s streak=%d state=%d',
            bank, pc, stage1f_pc[target], actual, bank0_signature, streak, state))
        end
      end
    end
  end)
  handles.bank = mem:install_write_tap(0x2ffff0, 0x2ffff1, 'campaign_bank', function(_, data, mask)
    if final_win > 0 then
      event('bank_write', string.format('pc=%06x data=%04x mask=%04x prior=%d stage=%02x streak=%d',
        h.cpu.state.CURPC.value, data, mask, mem:read_u8(0x105f02),
        mem:read_u8(0x10b005), mem:read_u8(0x10e216)))
    end
  end)

  emu.register_frame_done(function()
    if finished then return end
    local f = h.frame()
    if f % 60 == 0 then exceptions.sample() end
    if exception_seen then finish('native_exception'); return end
    if f >= limit then finish('frame_limit'); return end
    if reset_seen then finish('machine_reset'); return end
    local state, bank, lock = mem:read_u8(0x10b004), mem:read_u8(0x105f02), mem:read_u8(0x10c120)
    local result, players = mem:read_u8(0x10c1da), mem:read_u8(0x10b408)
    if cursor_ready > 0 and not character_confirmed and f >= cursor_ready + 40 and f >= next_move then
      local id = mem:read_u8(0x10b070)
      if id == target then
        character_confirmed = true
        h.p1(f + 10, 'A', 8)
        event('character_confirm', 'id=' .. id)
      else
        local steps = path(id)
        if not steps or #steps == 0 then finish('character_unreachable'); return end
        h.p1(f + 1, steps[1], 3)
        next_move = f + 14
      end
    end
    if os.getenv('WHPR_ZEUS_JANNE') == '1' then
      if character_confirmed and fights == 0 then
        mem:write_u8(0x105f7e,0xa5); mem:write_u8(0x105f7f,0x17)
      elseif wins == 1 and fights == 1 then
        mem:write_u8(0x105f7e,0xa5); mem:write_u8(0x105f7f,0x15)
      else
        mem:write_u8(0x105f7e,0)
      end
    end
    if mode_ready == 0 or f < 1900 then return end
    local combat = state == 2 and bank >= 2 and bank <= 7 and mem:read_u8(0x105f00) == 1
    if combat and lock == 0 and previous_lock ~= 0 then pending_fight = f end
    previous_lock = lock
    if pending_fight and f >= pending_fight + 20 then
      if not combat or lock ~= 0 or players ~= 1 then finish('fight_entry_unstable'); return end
      fights = fights + 1
      active, forced = 0, false
      pending_fight = nil
      local fighter, opponent = mem:read_u8(0x106004), mem:read_u8(0x106104)
      event('fight', string.format('number=%d fighter=%d opponent=%d stage=%02x bank=%d',
        fights, fighter, opponent, mem:read_u8(0x10b005), bank))
      if fighter ~= target or fights ~= wins + 1 then finish('fight_sequence'); return end
      if fights == 1 and (opponent ~= expected_first or mem:read_u8(0x10b005) ~= expected_stage) then finish('wrong_first_route'); return end
      if fights == 2 and (opponent ~= expected_next or bank == 4 or route_reads < 2) then finish('wrong_second_route'); return end
    end
    if fights > wins and combat and lock == 0 and result == 0 then
      active = active + 1
      local x1, x2 = mem:read_u16(0x100002), mem:read_u16(0x100102)
      joy['P1 Left']:set_value(x1 > x2 + 0x1000 and 1 or 0)
      joy['P1 Right']:set_value(x1 + 0x1000 < x2 and 1 or 0)
      joy['P1 A']:set_value(f % 11 < 4 and 1 or 0)
      joy['P1 B']:set_value(f % 17 < 4 and 1 or 0)
      joy['P1 C']:set_value(f % 19 < 5 and 1 or 0)
      joy['P1 D']:set_value(f % 37 < 4 and 1 or 0)
      if fights == 2 then
        next_live = next_live + 1
        if next_live >= 180 then event('target_transition_pass', 'next_live=180'); finish(nil); return end
      end
      if fights == 1 and active >= first_live and not forced then
        -- Force the native KO path promptly; low life alone let the CPU
        -- occasionally beat P1 before the next hit landed.
        mem:write_u8(0x10610c, 0xff)
        forced = true
        event('accelerated_opponent', 'number=' .. fights)
      end
    else
      release()
    end
    if fights > wins and result == 3 then
      wins = wins + 1
      result_frame = f
      local loser = mem:read_u8(0x10c130)
      event('win_result', string.format('number=%d loser=%d stage=%02x bank=%d',
        wins, loser, mem:read_u8(0x10b005), bank))
      if loser ~= 2 then finish('unexpected_winner'); return end
      if wins == wins_required then
        final_win = f
        event('final_target_win', string.format('opponent=%d stage=%02x bank=%d streak=%d',
          mem:read_u8(0x106104), mem:read_u8(0x10b005), bank, mem:read_u8(0x10e216)))
      end
    end
    local phase = string.format('%d/%d/%d/%d', state, bank, result, players)
    if phase ~= previous_phase and (f > result_frame or fights > 0) then
      event('phase', string.format('state=%d bank=%d result=%d players=%d stage=%02x streak=%d',
        state, bank, result, players, mem:read_u8(0x10b005), mem:read_u8(0x10e216)))
      previous_phase = phase
    end
    if final_win > 0 then
      local elapsed = f - final_win
      for _, offset in ipairs({500, 2000, 5000, 8500, 12000}) do
        if elapsed == offset then snapshot('postfinal-' .. offset) end
      end
      if wins_required == 12 then
        if bank == 0 and bank0_frame == 0 then
          bank0_frame = f
          event('bank0', string.format('stage=%02x state=%d', mem:read_u8(0x10b005), state))
        end
        if state == 7 and players == 0 and ending_start == 0 then
          ending_start = f
          event('ending_start', 'state=7')
        end
        if ending_start > 0 and state == 7 then
          ending_frames = ending_frames + 1
          if handoff_problem then finish(handoff_problem); return end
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
        if state == 0 and players == 0 and postfinal_title == 0 then
          if not state15_seen then finish('premature_title'); return end
          postfinal_title = f
          event('title_return', string.format('elapsed=%d', elapsed))
        end
        if postfinal_title > 0 and f == postfinal_title + 120 then
          snapshot('title-return')
          if fights ~= 12 or wins ~= 12 or not stage1f_write_seen or
              not stage1f_bank0 or
              ending_frames < 5000 or game_over_frames < 300 or
              not shots['ending-120'] or not shots['ending-480'] or
              not shots['ending-5000'] or
              (ending_frames > 8500 and not shots['ending-8500']) or
              not shots['game-over-start'] or not shots['game-over-120'] then
            finish('ending_sequence'); return
          end
          finish(nil); return
        end
        if elapsed > 18000 then finish('ending_timeout'); return end
      elseif elapsed >= 3500 then
        finish('ending_not_qualified'); return
      end
    end
    if fights > 0 and players == 0 and bank == 0 and wins < wins_required then
      finish('campaign_returned_to_boot')
    end
  end)
end

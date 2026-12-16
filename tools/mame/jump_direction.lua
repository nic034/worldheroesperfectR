-- Observe real controller inputs and each jump trajectory in a live versus
-- fight. The shared fixture selects characters/arena; this probe never writes
-- player positions, orientation, state, life, velocity, input history or speed.
return function(h)
  local mem, cpu = h.mem, h.cpu
  local directory = assert(debug.getinfo(1, 'S').source:sub(2):match('^(.*[/\\])'))
  local output = assert(os.getenv('OUT'))
  local turbo = os.getenv('WHPR_NATIVE_TURBO') == 'p1'
  local side = assert(tonumber(os.getenv('WHPR_SIDE')))
  local facing = assert(os.getenv('WHPR_JUMP_FACING'))
  local repeats = assert(tonumber(os.getenv('WHPR_JUMP_REPEATS')))
  local first = 0x100000 + (side - 1) * 0x100
  local second = 0x100100 - (side - 1) * 0x100
  local csv = assert(io.open(output .. '/jumps.csv', 'w'))
  local delays = assert(io.open(output .. '/delay-events.csv', 'w'))
  delays:write('trial,frame,pc,old,new,state,input\n')
  local taps, menus, closed = {}, 0, false
  local function signed(n) return ((n + 0x8000) & 0xffff) - 0x8000 end
  local function pos(b) return mem:read_u16(b + 2), mem:read_u16(b) end
  local function state(b) return (mem:read_u16(b+0x60da)-mem:read_u16(b+0x64)) & 0xffff end
  local function direction(right) return right and 'Right' or 'Left' end
  local goal_right = facing == 'right'
  local function active()
    return mem:read_u8(0x10b004) == 2 and mem:read_u8(0x10b408) == 3
      and mem:read_u8(0x10c120) == 0 and mem:read_u8(0x10c1da) < 3
  end

  -- Choose via the actual visible player-one speed selector, not by poking RAM.
  taps.menu = mem:install_write_tap(0x105f80, 0x105f81, 'jump-speed-menu', function(_, data, mask)
    if mask & 0xff == 0 then return end
    if data & 0xff == 1 then
      menus = menus + 1
      local f = h.frame()
      if turbo then h.p1(f+16, 'Down', 5) end
      h.p1(f+38, 'A', 5)
    elseif mem:read_u8(0x105f81) == 1 then
      print(('JUMP_MENU selected=%02x'):format(mem:read_u8(0x105f80)))
    end
  end)

  local cases = {}
  local patterns = assert(os.getenv('WHPR_JUMP_PATTERNS'))
  for rep = 1, repeats do
    for _, pattern in ipairs({'direct','horizontal-first','up-first','walk','dash'}) do
      if patterns:find(pattern, 1, true) then
        for _, name in ipairs(pattern == 'direct' and {'up', 'back', 'forward'} or {'back','forward'}) do
          cases[#cases+1] = {name=name, repeat_no=rep, pattern=pattern, hold=(rep % 2 == 1 and 6 or 3)}
        end
      end
    end
  end
  local index, trial, phase = 1, nil, 'setup'
  local left_slot, right_slot, ground, target_ground, stage
  local settling, previous_x, previous_other, previous_y, previous_target_y = 0, nil, nil, nil, nil
  local cross_at, cross_right, cross_attempts = nil, false, 0
  local reposition_at, completed_at, begun, last_t = nil, nil, nil, nil
  local input_samples, matching_samples, all_samples = 0, 0, 0
  local joystick = side == 1 and 0x300000 or 0x340000
  local tag = h.aes and (':ctrl' .. side .. ':joy:JOY') or (':edge:joy:JOY' .. side)
  local port = assert(h.m.ioport.ports[tag])
  taps.input = mem:install_read_tap(joystick, joystick+1, 'jump-controller-bus', function(_, data, mask)
    if not trial or mask & 0xff00 == 0 then return end
    all_samples = all_samples + 1
    if trial.pressed then
      input_samples = input_samples + 1
      if ((data >> 8) & 15) == trial.mask then matching_samples = matching_samples + 1 end
    end
  end)

  taps.delay = mem:install_write_tap(first+0x6040, first+0x6041, 'jump-delay-write', function(_, data, mask)
    if not trial or mask & 0xff00 == 0 then return end
    delays:write(table.concat({index,h.frame(),cpu.state.CURPC.value,mem:read_u8(first+0x6040),
      (data >> 8) & 255,state(first),mem:read_u8(first+0x6000)}, ',') .. '\n')
  end)
  csv:write('trial,repeat,frame,t,direction,pattern,facing,hold,mask,phase,speed,stage,x,y,other_x,other_y,state,other_state,life,other_life,input,input_prev,delay,port,reads,matched,total_reads\n')
  local function sample(t, x, y, ox, oy)
    local c = trial.case
    csv:write(table.concat({index, c.repeat_no, h.frame(), t-trial.start, c.name, c.pattern, facing,
      c.hold, trial.mask, trial.phase, mem:read_u8(0x105f80),
      mem:read_u8(0x10b005), x, y, ox, oy, state(first), state(second),
      mem:read_u8(first+0x600c), mem:read_u8(second+0x600c),
      mem:read_u8(first+0x6000), mem:read_u8(first+0x6001), mem:read_u8(first+0x6040), port:read() & 15,
      input_samples, matching_samples, all_samples}, ',') .. '\n')
    input_samples, matching_samples, all_samples = 0, 0, 0
  end
  local function finish(reason)
    if closed then return end
    closed = true
    assert(csv:close())
    assert(delays:close())
    print(('JUMP_RESULT trials=%d/%d menus=%d speed=%02x reason=%s'):format(index-1, #cases, menus,
      mem:read_u8(0x105f80), reason))
  end
  taps.stop = emu.add_machine_stop_notifier(function() finish(completed_at and 'complete' or phase) end)
  _G.whpr_jump_direction = taps

  dofile(directory .. 'frame_probe.lua')(h, function(t, set, j1, j2, right)
    if closed or completed_at then return end
    if not active() then
      if begun then finish('fight-inactive') end
      return
    end
    if begun and t ~= last_t + 1 then finish('noncontiguous-fight'); return end
    begun, last_t = true, t
    local x,y = pos(first)
    local ox,oy = pos(second)
    local delta = signed(ox-x)
    if t < 45 then return end
    if phase == 'setup' then
      ground, target_ground, stage = y, oy, mem:read_u8(0x10b005)
      left_slot, right_slot = right and x or ox, right and ox or x
      print(('JUMP_SETUP side=%d x=%04x other=%04x y=%04x other_y=%04x slots=%04x,%04x stage=%02x'):format(
        side, x, ox, y, oy, left_slot, right_slot, stage))
      phase = 'reposition'
      reposition_at = t
    end
    if phase == 'cross' then
      local age = t-cross_at
      if age < 6 then
        set(j1, 1, 'Up', true)
        set(j1, 1, direction(cross_right), true)
      elseif age >= 65 then
        phase, reposition_at, settling = 'reposition', t, 0
      end
      return
    end
    if phase == 'reposition' then
      if t-reposition_at > 400 then finish('reposition-timeout'); return end
      if right ~= goal_right then
        -- Walk into jumping range, then use an ordinary forward jump to cross
        -- the opponent. Do not assign a facing flag or any coordinate.
        if math.abs(delta) <= 0x2600 or (x == previous_x and settling > 8) then
          cross_attempts = cross_attempts + 1
          if cross_attempts > 6 then finish('crossover-timeout'); return end
          cross_at, cross_right, phase = t, right, 'cross'
          set(j1, 1, 'Up', true)
          set(j1, 1, direction(cross_right), true)
        else
          set(j1, 1, direction(right), true)
          settling = x == previous_x and settling + 1 or 0
        end
        previous_x = x
        return
      end
      local a, b = goal_right and left_slot or right_slot, goal_right and right_slot or left_slot
      local da, db = signed(a-x), signed(b-ox)
      local in_position = math.abs(da) <= 0x400 and math.abs(db) <= 0x400
      if math.abs(da) > 0x400 then set(j1, 1, direction(da > 0), true) end
      if math.abs(db) > 0x400 then set(j2, 2, direction(db > 0), true) end
      local still = previous_x == x and previous_other == ox and previous_y == y and previous_target_y == oy
      local s1, s2 = state(first), state(second)
      local idle = (s1 == 4 or s1 == 5) and (s2 == 4 or s2 == 5)
      settling = in_position and still and signed(y-oy) == signed(ground-target_ground) and idle and settling + 1 or 0
      previous_x, previous_other, previous_y, previous_target_y = x, ox, y, oy
      if settling < 10 + index % 5 then return end
      local c = cases[index]
      local horizontal = c.name == 'up' and 0 or ((c.name == 'forward') == right and 1 or -1)
      local mask = 15 ~ (1 | (horizontal > 0 and 8 or horizontal < 0 and 4 or 0))
      local lead = ({direct=0,['horizontal-first']=1,['up-first']=1,walk=8,dash=12})[c.pattern]
      trial = {start=t, case=c, horizontal=horizontal, mask=mask, pressed=false, lead=lead, phase='released'}
      phase = 'trial'
      input_samples, matching_samples, all_samples = 0, 0, 0
    end
    if phase == 'trial' then
      local age = t - trial.start
      sample(t, x, y, ox, oy)
      local c=trial.case
      trial.pressed = age >= trial.lead and age < trial.lead+c.hold
      if age < trial.lead then
        trial.phase = 'lead'
        if c.pattern == 'up-first' then set(j1, 1, 'Up', true)
        elseif c.pattern ~= 'dash' or age < 2 or age >= 4 then
          set(j1, 1, direction(trial.horizontal > 0), true)
        end
      elseif trial.pressed then
        trial.phase = 'held'
        set(j1, 1, 'Up', true)
        if trial.horizontal ~= 0 then set(j1, 1, direction(trial.horizontal > 0), true) end
      else trial.phase = 'released' end
      if age >= trial.lead+70 then
        index, trial, phase, settling = index+1, nil, 'reposition', 0
        reposition_at = t
        if index > #cases then
          completed_at = t
          finish('complete')
          h.m:exit()
        end
      end
    end
  end)
end

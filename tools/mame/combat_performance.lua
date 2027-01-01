-- Compare game updates with video IRQs on the native 68000 clock.
return function(h)
  local mem, cpu, machine = h.mem, h.cpu, h.m
  local output = assert(os.getenv('OUT'))
  local script = debug.getinfo(1, 'S').source:sub(2)
  local directory = assert(script:match('^(.*[/\\])'))
  if os.getenv('WHPR_SATELLITE_AUDIO') == '1' then
    dofile(directory .. 'satellite_audio.lua')(h, output)
  end
  local csv = assert(io.open(output .. '/cadence.csv', 'w'))
  local sequence, duration = {}, 0
  local mirror = os.getenv('WHPR_PERF_MIRROR') == '1'
  local guard = os.getenv('WHPR_PERF_DEFENSE') == 'guard' and not mirror
  for token in assert(os.getenv('WHPR_PERF_SEQUENCE')):gmatch('%S+') do
    local direction, buttons, frames = token:match('^([1-9])([ABCD]*):(%d+)$')
    assert(direction and tonumber(frames) > 0, 'Invalid controller step ' .. token)
    duration = duration + tonumber(frames)
    sequence[#sequence + 1] = {direction = tonumber(direction), buttons = buttons, until_frame = duration}
  end
  local period = assert(tonumber(os.getenv('WHPR_PERF_PERIOD')))
  assert(#sequence > 0 and period > duration, 'The controller script must leave a recovery interval')
  local clock = 12000000
  local attacker = tonumber(os.getenv('WHPR_SIDE') or '1')
  local first = 0x100000 + (attacker - 1) * 0x100
  local second = 0x100100 - (attacker - 1) * 0x100
  local started, prev, prev_time, started_at = false, nil, nil, nil
  local ticks, raster_irqs, video_irqs, last_step, interrupted, segment = 0, 0, 0, nil, 0, 0

  local function state(base)
    return (mem:read_u16(base + 0x60da) - mem:read_u16(base + 0x64)) & 0xffff
  end

  local function active()
    return started and mem:read_u8(0x10b004) == 2 and mem:read_u8(0x10c120) == 0
      and mem:read_u8(0x10b408) == 3 and mem:read_u8(0x10c1da) < 3
  end

  if os.getenv('WHPR_PERF_RASTER') == '1' then
    dofile(directory .. 'raster_detail.lua')(h, {
      stage = assert(tonumber(os.getenv('STAGE'), 16)),
      active = active,
    })
  end
  if os.getenv('WHPR_TURBO_MOVEMENT') == '1' then
    dofile(directory .. 'turbo_movement.lua')(h, active)
  end
  if os.getenv('WHPR_NATIVE_TURBO') and os.getenv('WHPR_NATIVE_TURBO') ~= '' then
    dofile(directory .. 'turbo_native_probe.lua')(h, active)
  end

  local phases = os.getenv('WHPR_PERF_PHASES') == '1'
    and dofile(directory .. 'cadence_phases.lua')(h, output) or nil

  local wait_counter = os.getenv('WHPR_WAIT_COUNTER_TRACE') == '1'
    and dofile(directory .. 'dm_wait_probe.lua')(h, output) or nil

  local sprite_bus = os.getenv('WHPR_SPRITE_BUS_TRACE') == '1'
    and dofile(directory .. 'dm_sprite_bus_trace.lua')(h, output) or nil
  local cpu_cost = os.getenv('WHPR_CPU_COST_TRACE') == '1'
    and dofile(directory .. 'dm_cpu_cost_trace.lua')(h, output) or nil

  csv:write('segment,frame,updates,interrupted_pc,period_cycles,update_offset_cycles,raster_irqs,video_irqs,stage,bank,')
  csv:write('state,opponent_state,hitstop,opponent_hitstop,life,opponent_life,move,opponent_move\n')
  local step = mem:install_write_tap(0x300000, 0x300001, 'whpr-combat-update', function(_, _, mask)
    if prev and mask & 0xff ~= 0 and cpu.state.CURPC.value == 0xe7b2 then
      -- The native frame service kicks the watchdog on entry at $E7B2.
      ticks = ticks + 1
      last_step = machine.time:as_double()
      if phases then phases.update() end
      if wait_counter then wait_counter.update() end
    end
  end)
  local video = mem:install_write_tap(0x3c000c, 0x3c000d, 'whpr-video-cadence', function(_, data, mask)
    if mask ~= 0xffff or not started then return end
    if data == 2 then
      raster_irqs = raster_irqs + 1
      if phases and prev then
        local pc = cpu.state.CURPC.value
        local sp = (cpu.state.A7 or cpu.state.SP).value
        phases.ack(data, pc, pc == 0x10ea80 and mem:read_u32(sp + 2) or 0)
      end
      return
    end
    if data == 4 and cpu.state.CURPC.value == 0x9250 then
      local sp = (cpu.state.A7 or cpu.state.SP).value
      interrupted = mem:read_u32(sp + 2)
      video_irqs = video_irqs + 1
      if phases and prev then phases.ack(data, 0x9250, interrupted) end
    end
  end)
  -- The video callback marks the interval even if the CPU acknowledges VBlank late.
  emu.register_frame_done(function()
    local frame = h.frame()
    local now = machine.time:as_double()
    if active() then
      if prev then
        local offset = last_step and math.floor((last_step - prev_time) * clock + 0.5) or -1
        if phases then phases.flush(segment, frame, prev_time) end
        if cpu_cost then cpu_cost.flush(segment, frame, prev_time) end
        if sprite_bus then sprite_bus.flush(segment, frame, prev_time) end
        if wait_counter then wait_counter.flush(segment, frame, prev_time) end
        csv:write(string.format('%d,%d,%d,%x,%d,%d,%d,%d,%02x,%d,%x,%x,%d,%d,%d,%d,%x,%x\n',
          segment, frame, ticks, interrupted, math.floor((now - prev_time) * clock + 0.5),
          offset, raster_irqs, video_irqs, mem:read_u8(0x10b005), mem:read_u8(0x105f02), state(first), state(second),
          mem:read_u8(first + 0x6045) & 127, mem:read_u8(second + 0x6045) & 127,
          mem:read_u8(first + 0x600c), mem:read_u8(second + 0x600c),
          mem:read_u16(first + 0x60f8), mem:read_u16(second + 0x60f8)))
      else
        if phases then phases.flush() end
        segment = segment + 1
        if cpu_cost then cpu_cost.flush(segment, frame, nil) end
        if sprite_bus then sprite_bus.flush(segment, frame, nil) end
        if wait_counter then wait_counter.flush(segment, frame, nil) end
      end
      prev, prev_time = frame, now
    else
      if phases then phases.flush() end
      if cpu_cost and prev then cpu_cost.flush(nil, frame, nil) end
      if sprite_bus and prev then sprite_bus.flush(nil, frame, nil) end
      if wait_counter and prev then wait_counter.flush(nil, frame, nil) end
      prev, prev_time = nil, nil
    end
    ticks, raster_irqs, video_irqs, last_step, interrupted = 0, 0, 0, nil, 0
  end)
  local stop = emu.add_machine_stop_notifier(function()
    assert(csv:close())
  end)
  _G.whpr_combat_performance = {step, video, stop, phases, cpu_cost, sprite_bus, wait_counter}

  local function input(set, fields, side, facing_right, command)
    local horizontal = (command.direction - 1) % 3
    set(fields, side, 'Down', command.direction <= 3)
    set(fields, side, 'Up', command.direction >= 7)
    set(fields, side, 'Left', horizontal == (facing_right and 0 or 2))
    set(fields, side, 'Right', horizontal == (facing_right and 2 or 0))
    for button in command.buttons:gmatch('.') do set(fields, side, button, true) end
  end

  dofile(directory .. 'frame_probe.lua')(h, function(t, set, j1, j2, right)
    started = true
    if not started_at then started_at = t end
    if t < started_at + 20 then return end
    if guard then set(j2, 2, right and 'Right' or 'Left', true) end
    local phase = (t - started_at - 20) % period
    for _, command in ipairs(sequence) do
      if phase < command.until_frame then
        input(set, j1, 1, right, command)
        if mirror then input(set, j2, 2, not right, command) end
        break
      end
    end
  end)
end

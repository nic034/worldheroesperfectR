-- Native 68000 exception observations. Requires -debug -debugger none.
-- MAME 0.276: m68000gen.py emits debugger_exception_hook(vector), and
-- debugcpu.cpp dispatches epset independently of ordinary vector-table reads.
-- https://github.com/mamedev/mame/blob/mame0276/src/devices/cpu/m68000/m68000gen.py
-- https://github.com/mamedev/mame/blob/mame0276/src/emu/debug/debugcpu.cpp
-- https://github.com/mamedev/mame/blob/mame0276/src/frontend/mame/luaengine_debug.cpp
-- This module changes debugger counters/exceptionpoints, never emulated RAM.
-- emit(code, fields, state, multiplicity): fields=nil means count-only.
-- CURPC identifies the current instruction; pipeline PC can hold a fault
-- address. SR is the value at the native hook, not the saved pre-fault SR.
return function(H, emit, counts)
  assert(os.getenv('WHPR_HW_EXCEPTIONS') == '1', 'WHPR_HW_EXCEPTIONS=1 is required')
  assert(emu.app_version() == '0.276', 'native exception observer requires MAME 0.276')
  assert(H.cpu.shortname == 'm68000', 'native exception observer requires the m68000 core')
  local debugger = assert(H.m.debugger, 'native exception observer requires -debug -debugger none')
  assert(H.cpu.debug, 'maincpu debugger interface is unavailable')
  assert(not H.whpr_hardware_exceptions, 'native exception observer already installed')
  local arm_frame = tonumber(os.getenv('WHPR_HW_ARM_FRAME') or '500')
  assert(arm_frame and arm_frame >= 0 and arm_frame % 1 == 0, 'invalid exception arm frame')
  assert(H.frame() <= arm_frame, 'native exception observer installed after arm frame')
  local LIMIT, MAX_LOG_BATCH = 16, 4096
  local names = {
    [2]='CPU_BUS_ERROR', [3]='CPU_ADDRESS_ERROR', [4]='CPU_ILLEGAL_INSTRUCTION',
    [5]='CPU_DIVIDE_BY_ZERO', [6]='CPU_CHK', [7]='CPU_TRAPV',
    [8]='CPU_PRIVILEGE_VIOLATION', [9]='CPU_TRACE', [10]='CPU_LINE_A', [11]='CPU_LINE_F',
  }
  local native, startup, details, points = {}, {}, {}, {}
  for _, name in pairs(names) do native[name], startup[name], details[name] = 0, 0, 0 end
  local cursor = #debugger.consolelog
  local query = 0
  local phase, closed, startup_closed, failure = 'startup', false, false, nil
  local errors, listing = 0, nil
  local start_frame, start_time = H.frame(), H.m.time:as_double()
  local last_frame, last_time = start_frame, start_time
  local result
  counts.cpu_exceptions, counts.cpu_exceptions_startup, counts.cpu_exceptions_armed = 0, 0, 0
  counts.cpu_exception_details, counts.cpu_exception_details_suppressed, counts.cpu_exception_polls = 0, 0, 0
  local holder = {registration_thread=coroutine.running()}
  H.whpr_hardware_exceptions = holder

  local function stamp()
    return {frame=H.frame(), time=H.m.time:as_double(), pc=H.cpu.state.CURPC.value,
      sr=H.cpu.state.SR.value, observation_phase=phase, source='native_exception_hook'}
  end
  local function hex(token)
    assert(type(token) == 'string' and token:match('^[0-9A-Fa-f]+$'), 'invalid native hexadecimal field')
    local n = tonumber(token, 16)
    assert(n and n >= 0 and n % 1 == 0, 'native counter overflow or invalid value')
    return n
  end
  local function tokens(text)
    local values = {}
    for token in text:gmatch('%S+') do values[#values+1] = hex(token) end
    return values
  end
  local function read_log()
    local log, rows = debugger.consolelog, {}
    local ending = #log
    assert(ending >= cursor, 'debugger console sequence moved backwards')
    assert(ending-cursor <= MAX_LOG_BATCH, 'debugger console collection budget exceeded')
    for i=cursor+1,ending do
      local line = log[i]
      assert(type(line) == 'string', 'debugger console overflow: an unread line was lost')
      rows[#rows+1] = line
    end
    cursor = ending
    return rows
  end
  local function command(text)
    debugger:command(text)
    return read_log()
  end
  local function acknowledgement(text, pattern)
    local rows = command(text)
    assert(#rows == 1, 'unexpected debugger command response: ' .. text)
    local matched = rows[1]:match(pattern)
    assert(matched, 'debugger command rejected: ' .. rows[1])
    return matched
  end
  local function problem(message)
    if failure then return end
    failure, errors = tostring(message), errors + 1
    print('HARDWARE_OBSERVER_ERROR native exceptions: ' .. failure)
    emit('OBSERVER_ERROR', {reason='native exceptions: ' .. failure,
      source='native_exception_hook', observation_phase=phase}, stamp(), 1)
  end
  local function guarded(fn)
    if failure or closed then return false end
    local ok, why = pcall(fn)
    if not ok then problem(why) end
    return ok
  end
  local function update_counts()
    local total, before, detailed = 0, 0, 0
    for _, name in pairs(names) do
      total, before, detailed = total+native[name], before+startup[name], detailed+details[name]
    end
    counts.cpu_exceptions, counts.cpu_exceptions_startup = total, before
    counts.cpu_exceptions_armed = total-before
    counts.cpu_exception_details = detailed
    counts.cpu_exception_details_suppressed = total-detailed
  end
  local function poll()
    query = query + 1
    local fmt, vars = {}, {}
    for i=0,9 do fmt[#fmt+1]='%X'; vars[#vars+1]='temp'..i end
    local rows = command(string.format('printf "WHPR_EXC_C %X %s",%s', query,
      table.concat(fmt,' '), table.concat(vars,',')))
    local received, totals = {}, nil
    for _, line in ipairs(rows) do
      local detail = line:match('^WHPR_EXC_D (.+)$')
      local census = line:match('^WHPR_EXC_C (.+)$')
      if detail then
        local v = tokens(detail)
        assert(#v == 11 and names[v[1]], 'malformed native exception detail')
        received[#received+1] = v
      elseif census then
        local v = tokens(census)
        assert(#v == 11 and v[1] == query and not totals, 'invalid or duplicate native counter response')
        totals = v
      elseif line:find('WHPR_EXC_', 1, true) then
        error('malformed native observer console marker')
      end
    end
    assert(totals, 'native exception counter response missing')
    local batch_details = {}
    for _, name in pairs(names) do batch_details[name] = 0 end
    -- Check the entire batch before publishing any counters or events.
    for _, v in ipairs(received) do
      local name = names[v[1]]
      batch_details[name] = batch_details[name]+1
      assert(v[2] == details[name]+batch_details[name] and v[2] <= LIMIT,
        'native exception detail sequence is incomplete')
    end
    for vector=2,11 do
      local name, total = names[vector], totals[vector]
      assert(total >= native[name], 'native exception counter moved backwards')
      assert(math.min(total,LIMIT) == details[name]+batch_details[name],
        'native exception counter/detail mismatch')
    end
    local observed = stamp()
    for _, v in ipairs(received) do
      local name = names[v[1]]
      local state = {frame=observed.frame, time=observed.time, pc=v[3], sr=v[5],
        observation_phase=phase, source='native_exception_hook'}
      emit(name, {vector=v[1], native_occurrence=v[2], pipeline_pc=v[4], sp=v[6], ir=v[7],
        exception_screen_frame=v[8], exception_hpos=v[9], exception_vpos=v[10],
        native_totalcycles=v[11], context_stage='native_hook_before_stack',
        context_time='lua_collection', observation_phase=phase, source='native_exception_hook'}, state, 1)
    end
    for vector=2,11 do
      local name, total = names[vector], totals[vector]
      local omitted = total-native[name]-batch_details[name]
      if omitted > 0 then emit(name, nil, observed, omitted) end
      native[name] = total
      details[name] = details[name]+batch_details[name]
      if phase == 'startup' then startup[name] = total end
    end
    last_frame, last_time = observed.frame, observed.time
    counts.cpu_exception_polls = counts.cpu_exception_polls+1
    update_counts()
  end
  local function arm()
    if startup_closed or failure or closed then return end
    guarded(function()
      assert(H.frame() == arm_frame, 'native exception startup boundary was missed')
      poll() -- Include every event that preceded the boundary, before changing phase.
      startup_closed, phase = true, 'armed'
    end)
  end
  local function sample()
    if failure or closed then return false end
    if not startup_closed and H.frame() >= arm_frame then arm(); return not failure end
    return guarded(poll)
  end
  local function snapshot()
    local all, before, after, seen = {}, {}, {}, {}
    for _, name in pairs(names) do
      all[name], before[name], after[name], seen[name] = native[name], startup[name], native[name]-startup[name], details[name]
    end
    return {enabled=true, backend='mame-epset', context_time='lua_collection', healthy=not failure,
      observer_errors=errors, coverage_start_frame=start_frame, coverage_start_time=start_time,
      arm_frame=arm_frame, startup_closed=startup_closed, closed=closed,
      native_counts=all, startup_counts=before, armed_counts=after, detail_counts=seen,
      last_poll_frame=last_frame, last_poll_time=last_time, detail_limit=LIMIT,
      failure=failure, vectors='2..11; TRAP #15/vector 47 is excluded',
      sp_basis='MAME m68000 SP is the supervisor stack pointer',
      qualification='Native-hook observation; positive-control qualification is reported by the runner'}
  end
  local function finish()
    if closed then return result end
    sample()
    if not failure then
      guarded(function()
        local current = table.concat(command('eplist'),'\n')
        assert(current == listing, 'native exceptionpoints changed during observation')
      end)
    end
    -- Clear only our exceptionpoints. A cleanup problem also invalidates the probe.
    for _, index in ipairs(points) do
      local ok, why = pcall(acknowledgement, string.format('epclear %X',index), '^Exception point ([0-9A-Fa-f]+) cleared$')
      if not ok then problem(why) end
    end
    closed = true
    result = snapshot()
    return result
  end

  -- The ten debugger temporaries are instrumentation state, not CPU registers.
  -- Refuse an existing exceptionpoint set that could intercept the same hook.
  local previous_cpu = debugger.visible_cpu
  debugger.visible_cpu = H.cpu
  local ok, why = pcall(function()
    acknowledgement('eplist', '^No exception points currently installed.*$')
    for vector=2,11 do
      local n = vector-2
      assert(#command(string.format('do temp%d=0',n)) == 0, 'cannot initialise native exception counter')
      local text = string.format('epset %X,(temp%d=temp%d+1)<=10,{printf "WHPR_EXC_D %X %%X %%X %%X %%X %%X %%X %%X %%X %%X %%X",temp%d,curpc,pc,sr,sp,ir,frame,beamx,beamy,totalcycles;g}',
        vector,n,n,vector,n)
      points[#points+1] = hex(acknowledgement(text, '^Exception point ([0-9A-Fa-f]+) set$'))
    end
    listing = table.concat(command('eplist'),'\n')
    assert(listing:find('Device',1,true) and listing:find('WHPR_EXC_D',1,true), 'native exceptionpoint listing unavailable')
    poll() -- Verify all ten counters, not just command acknowledgements.
  end)
  debugger.visible_cpu = previous_cpu
  if not ok then
    for _, index in ipairs(points) do pcall(function() debugger:command(string.format('epclear %X',index)) end) end
    error('native exception observer setup: '..tostring(why))
  end
  H.at(arm_frame, arm)
  if H.frame() == arm_frame then arm() end
  holder.sample, holder.finish = sample, finish
  return holder
end

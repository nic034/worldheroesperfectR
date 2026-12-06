-- Read-only WHPR bus observer for MAME 0.276.  The Python runner owns verdicts.
-- SNK: https://www.neogeodev.org/NG.pdf (Hardware 6-10).
-- Address decoding: mamedev/mame, tag mame0276, src/mame/neogeo/neogeo.cpp.
-- Bus taps see 16-bit transfers, not the original instruction width.  A pair
-- of transfers cannot establish whether the CPU used MOVE.L or two MOVE.Ws.
return function(H)
  local path = os.getenv('WHPR_HW_TRACE')
  if not path or path == '' then return end
  assert(not H.whpr_hardware_watch, 'hardware observer already installed')
  local arm_frame = tonumber(os.getenv('WHPR_HW_ARM_FRAME') or '500')
  assert(arm_frame and arm_frame >= 0 and arm_frame % 1 == 0, 'invalid WHPR_HW_ARM_FRAME')
  local file = assert(io.open(path, 'w'))
  local machine, mem, cpu = H.m, H.mem, H.cpu
  local screen = assert(machine.screens[':screen'], 'hardware observer needs :screen')
  local session = os.getenv('WHPR_HW_SESSION') or ''
  local case = os.getenv('WHPR_HW_CASE') or ''
  local profile = os.getenv('WHPR_HW_PROFILE') or ''
  local LIMIT, DETAIL_LIMIT, HEARTBEAT = 10000, 16, 60
  local GAP_DETAIL_LIMIT = 64 -- MVS slot scans can report 25 read/write remaps after reset.
  local WATCHDOG_BUDGET = 0.100
  local MAME_MVS_WATCHDOG = 3244030 / 24000000
  local install_frame = math.max(0, arm_frame - 100)
  local run = {handles = {}, taps = {}}
  -- Unlike tap_helper, mame0276's add_change_notifier binding does not rebind
  -- its protected_function to the main Lua state.  Keep the registration
  -- coroutine alive; the autoboot coroutine otherwise becomes collectable.
  run.registration_thread = coroutine.running()
  H.whpr_hardware_watch = run -- Keep notifier subscriptions and taps alive.
  local counts = {bank_writes=0, vram_writes=0, watchdog_kicks=0,
    palette_writes=0, irq_acks=0, dm_frames=0, continue_frames=0,
    mode_entries=0, continue_returns=0, vram_data_writes=0,
    palette_bank_writes=0, palette_bios_reset_writes=0, mapping_changes=0, resets=0, bank_window_paused_frames=0}
  local event_counts, detail_counts = {}, {}
  local seq, suppressed, errors, armed_frames = 0, 0, 0, 0
  local armed, stopped, overflow, io_failed, installing = false, false, false, false, false
  local arm_time, last_frame, last_time, first_frame, last_heartbeat
  local last_kick, last_kick_pc, max_watchdog_gap = nil, nil, 0
  local watchdog_reported, mode_open, continue_pending = false, false, false
  local last_bank_request, palette_bank = nil, nil
  local reinstall, install_taps
  local taps_dirty, taps_installed = false, false
  local banks, exceptions, vram

  local function quote(s)
    return '"' .. tostring(s):gsub('[%z\1-\31\\"]', function(c)
      if c == '"' then return '\\"' elseif c == '\\' then return '\\\\' end
      return string.format('\\u%04x', c:byte())
    end) .. '"'
  end
  local function json(value)
    local t = type(value)
    if t == 'string' then return quote(value) end
    if t == 'boolean' then return value and 'true' or 'false' end
    if t == 'number' then
      assert(value == value and value ~= math.huge and value ~= -math.huge, 'non-finite trace number')
      return math.type(value) == 'integer' and tostring(value) or string.format('%.17g', value)
    end
    if t == 'nil' then return 'null' end
    assert(t == 'table', 'unsupported JSON value')
    local keys, parts = {}, {}
    for k in pairs(value) do assert(type(k) == 'string', 'JSON object key'); keys[#keys+1] = k end
    table.sort(keys)
    for _, k in ipairs(keys) do parts[#parts+1] = quote(k) .. ':' .. json(value[k]) end
    return '{' .. table.concat(parts, ',') .. '}'
  end
  local function now() return machine.time:as_double() end
  local function beam()
    -- MAME 0.276 has no Lua screen:vpos()/hpos().  Reconstruct its beam from
    -- time_until_pos and the exposed periods; round to the nearest pixel as
    -- screen_device does.  Coordinates are screen coordinates, not LSPC's
    -- vertical counter (whose NTSC origin is 0x100, not 0xf8).
    local period, pixel = screen.frame_period, screen.pixel_period
    local columns = math.floor(screen.scan_period / pixel + 0.5)
    local pixels = math.floor(period / pixel + 0.5)
    local position = math.floor((period - screen:time_until_pos(0, 0)) / pixel + 0.5) % pixels
    return position // columns, position % columns
  end
  local function context()
    local v, h = beam()
    return {frame=H.frame(), time=now(), pc=cpu.state.CURPC.value,
      sr=cpu.state.SR.value, dmact=mem:read_u8(0x105f02),
      rasok=mem:read_u8(0x105f0d), phase=mem:read_u8(0x10b004),
      stage=mem:read_u8(0x10b005), vpos=v, hpos=h}
  end
  local function io_error(message)
    if io_failed then return end
    io_failed, errors = true, errors + 1
    print('HARDWARE_OBSERVER_ERROR trace I/O: ' .. tostring(message))
  end
  local function raw_line(row)
    if io_failed then return false end
    row.seq = seq
    local ok, result, why = pcall(function() return file:write(json(row), '\n') end)
    if not ok or not result then io_error(ok and why or result); return false end
    seq = seq + 1
    return true
  end
  local function flush()
    if io_failed then return end
    local ok, result, why = pcall(function() return file:flush() end)
    if not ok or not result then io_error(ok and why or result) end
  end
  local function emit(row, final)
    if not final and seq >= LIMIT - 2 then
      if not overflow then
        overflow = true
        event_counts.TRACE_OVERFLOW = 1
        local mark = context()
        mark.kind, mark.code, mark.limit = 'event', 'TRACE_OVERFLOW', LIMIT
        if raw_line(mark) then detail_counts.TRACE_OVERFLOW = 1 else suppressed = suppressed + 1 end
        flush()
      end
      return false
    end
    return raw_line(row)
  end
  local function event(code, extra, state, multiplicity)
    local amount = multiplicity or 1
    assert(amount > 0 and amount % 1 == 0, 'invalid event multiplicity')
    event_counts[code] = (event_counts[code] or 0) + amount
    if multiplicity and not extra then
      suppressed = suppressed + amount
      return
    end
    local detail_limit = code == 'TAP_GAP' and GAP_DETAIL_LIMIT or DETAIL_LIMIT
    if (detail_counts[code] or 0) >= detail_limit then
      suppressed = suppressed + amount
      return
    end
    local row = state or context()
    -- Do not mutate a context reused by another event for this bus transfer.
    local copy = {}
    for k, v in pairs(row) do copy[k] = v end
    for k, v in pairs(extra or {}) do copy[k] = v end
    copy.kind, copy.code = 'event', code
    if emit(copy) then
      detail_counts[code] = (detail_counts[code] or 0) + 1
      suppressed = suppressed + amount - 1
    else suppressed = suppressed + amount end
  end
  local function observer_error(where, message)
    errors = errors + 1
    local reason = (where .. ': ' .. tostring(message)):sub(1, 600)
    if errors <= DETAIL_LIMIT then print('HARDWARE_OBSERVER_ERROR ' .. reason)
    elseif errors == DETAIL_LIMIT + 1 then print('HARDWARE_OBSERVER_ERROR further details suppressed') end
    -- If CPU/context access itself failed, retain an explicit incomplete event
    -- with the last known timestamp instead of recursively calling context().
    local ok, state = pcall(context)
    if not ok then state = {frame=H.frame(), time=last_time or arm_time or 0, pc=0, sr=0} end
    event('OBSERVER_ERROR', {reason=reason}, state)
  end
  local function guarded(where, fn)
    return function(...)
      if stopped then return end
      local ok, message = pcall(fn, ...)
      if not ok then observer_error(where, message) end
      -- No returned integer: a MAME tap must never modify the bus data.
    end
  end
  local function arm()
    if armed or H.frame() < arm_frame then return end
    if not taps_installed then install_taps() end
    if taps_dirty then reinstall() end
    if vram then vram.seed() end
    armed, arm_time = true, now()
    last_heartbeat = H.frame()
    emit({kind='arm', frame=H.frame(), time=arm_time})
    if H.frame() ~= arm_frame then
      event('TAP_GAP', {reason='late_arm', requested_frame=arm_frame})
    end
    flush()
  end
  local function active()
    if stopped then return false end
    if not armed then arm() end
    return armed
  end
  local function check_watchdog(state)
    local since = last_kick or arm_time
    if not since then return end
    local gap = state.time - since
    if gap < 0 then
      event('TAP_GAP', {reason='watchdog_clock_reversed', previous_time=since}, state)
      return
    end
    max_watchdog_gap = math.max(max_watchdog_gap, gap)
    if gap > WATCHDOG_BUDGET and not watchdog_reported then
      watchdog_reported = true
      event('WATCHDOG_GAP', {gap_seconds=gap, budget_seconds=WATCHDOG_BUDGET,
        since=last_kick and 'last_observed_kick' or 'observer_arm',
        last_kick_time=last_kick, last_kick_pc=last_kick_pc}, state)
    end
  end
  local function transfer(addr, data, mask)
    addr, data, mask = addr & 0xffffff, data & 0xffff, mask & 0xffff
    local base = addr & 0xfffffe
    -- On MAME's 16-bit space a byte tap may be word aligned and data may be
    -- duplicated in both lanes.  Only the enabled lane is the byte value.
    local value = mask == 0xff00 and ((data >> 8) & 0xff) or
      mask == 0x00ff and (data & 0xff) or (data & mask)
    return {address=base + (mask == 0x00ff and 1 or 0), bus_address=addr,
      word_address=base, data=data, mask=mask, value=value}
  end

  local function bank_write(addr, data, mask)
    if not active() then return end
    counts.bank_writes = counts.bank_writes + 1
    local x, state = transfer(addr, data, mask), context()
    if x.word_address ~= 0x2ffff0 then event('BANK_PORT_ALIAS', x, state) end
    if x.mask ~= 0xffff then event('BANK_BYTE', x, state) end
    if x.value > 6 then event('BANK_RANGE', x, state) end
    if x.value == 1 and state.dmact >= 2 and state.rasok ~= 0 and (state.sr & 0x0700) < 0x0200 then
      event('BANK_IRQ_ACTIVE', x, state)
    end
    if x.word_address == 0x2ffff0 and x.mask == 0xffff then
      last_bank_request = x.value -- A request, not proof of the mapped contents.
      if state.pc >= 0x4d76c and state.pc < 0x4d7a6 then
        if x.value == 1 and not mode_open then
          mode_open = true
          counts.mode_entries = counts.mode_entries + 1
          if continue_pending then
            counts.continue_returns = counts.continue_returns + 1
            continue_pending = false
          end
        elseif x.value == 0 then mode_open = false end
      end
    else last_bank_request = nil end
  end
  local function video_write(addr, data, mask)
    if not active() then return end
    counts.vram_writes = counts.vram_writes + 1 -- All LSPC bus writes.
    local x = transfer(addr, data, mask)
    x.register = 0x3c0000 | (x.word_address & 0x0e)
    if x.mask ~= 0xffff then event('VRAM_BYTE', x) end
    if x.word_address ~= x.register then event('VRAM_MIRROR', x) end
    if x.register == 0x3c0002 then counts.vram_data_writes = counts.vram_data_writes + 1 end
    if vram then vram.write(x) end
    -- MAME ignores the low lane for these LSPC registers.
    if x.register == 0x3c000c and (x.mask & 0xff00) ~= 0 then counts.irq_acks = counts.irq_acks + 1 end
  end
  local function watchdog_write(_, _, mask)
    if not active() or (mask & 0x00ff) == 0 then return end
    local state = context()
    check_watchdog(state) -- Also catches a long interval ending between VBLs.
    counts.watchdog_kicks = counts.watchdog_kicks + 1
    last_kick, last_kick_pc, watchdog_reported = state.time, state.pc, false
  end
  local function palette_write(addr, data, mask)
    if not active() then return end
    counts.palette_writes = counts.palette_writes + 1
    local v, h = beam()
    -- This is only an indicative scan-position observation for mame0276's
    -- 384x264 Neo Geo raster; it does not assert visible noise on hardware.
    local columns = math.floor(screen.scan_period / screen.pixel_period + 0.5)
    local lines = math.floor(screen.frame_period / screen.scan_period + 0.5)
    if columns == 384 and lines == 264 and v >= 16 and v < 240 and h >= 28 and h < 348 then
      local x = transfer(addr, data, mask)
      x.canonical_address = 0x400000 | (x.word_address & 0x1ffe)
      x.palette_bank = palette_bank
      if counts.resets > 0 then
        local pc = cpu.state.CURPC.value
        if pc >= 0xc00000 and pc < 0xc20000 then
          counts.palette_bios_reset_writes = counts.palette_bios_reset_writes + 1
        end
      end
      event('PALETTE_ACTIVE_ACCESS', x)
    end
  end
  local function system_write(addr, _, mask)
    if (mask & 0x00ff) == 0 then return end
    local reg = (addr | 1) & 0x1f
    if reg == 0x0f or reg == 0x1f then
      palette_bank = reg == 0x0f and 0 or 1
      if active() then counts.palette_bank_writes = counts.palette_bank_writes + 1 end
    end
  end

  local function frame_done()
    if exceptions then exceptions.sample() end
    if not taps_installed and H.frame() >= install_frame then install_taps() end
    if taps_installed and taps_dirty then reinstall() end
    if not active() then return end
    local state = context()
    local f = state.frame
    if last_frame and f <= last_frame then
      if f < last_frame then event('TAP_GAP', {reason='frame_reversed', previous_frame=last_frame}, state) end
      return -- Duplicated callbacks must not manufacture frame coverage.
    end
    local expected = last_frame and last_frame + 1 or arm_frame
    if f ~= expected then event('TAP_GAP', {reason='missing_frame_callback', expected_frame=expected}, state) end
    if last_time and state.time < last_time then
      event('TAP_GAP', {reason='emulated_time_reversed', previous_time=last_time}, state)
    end
    first_frame = first_frame or f
    last_frame, last_time, armed_frames = f, state.time, armed_frames + 1
    banks.sample(last_bank_request)
    if state.dmact >= 2 and state.dmact <= 6 then
      if state.phase == 2 and mem:read_u8(0x105f00) == 1 and mem:read_u8(0x10c120) == 0 then
        counts.dm_frames = counts.dm_frames + 1
      elseif state.phase == 9 then
        counts.continue_frames = counts.continue_frames + 1
        continue_pending = true
      end
    end
    check_watchdog(state)
    if vram then vram.check_recent_writes() end
    if f - last_heartbeat >= HEARTBEAT then
      if vram then vram.sample() end
      state.kind, state.armed_frames, state.last_bank_request = 'heartbeat', armed_frames, last_bank_request
      emit(state)
      last_heartbeat = f
      flush()
    end
  end
  reinstall = function()
    installing = true
    local ok, why = pcall(function()
      for _, tap in ipairs(run.taps) do tap:remove(); tap:reinstall() end
    end)
    installing = false
    if not ok then error(why) end
    taps_dirty = false
  end
  local function mapping_change(mode)
    if installing then return end
    local writes, reads = mode:find('w', 1, true), mode:find('r', 1, true)
    if not writes and not reads then return end
    if armed then
      counts.mapping_changes = counts.mapping_changes + 1
      event('TAP_GAP', {reason=writes and 'write_mapping_changed' or 'read_mapping_changed', mode=mode})
      if banks then banks.reset() end
      if vram then vram.seed() end
    end
    last_bank_request = nil
    -- Do not mutate handlers reentrantly while MAME is changing its map.
    -- The API gives neither the affected range nor a per-tap installed flag.
    -- Reinstall at the next frame and retain the post-arm continuity failure.
    if writes then taps_dirty = true end
  end
  local function reset()
    if armed then
      counts.resets = counts.resets + 1
      event('UNEXPECTED_RESET', {cause='not_determined'})
      if banks then banks.reset() end
      if vram then vram.seed() end
      flush()
    end
    mode_open, continue_pending, last_bank_request, palette_bank = false, false, nil, nil
    taps_dirty = true
  end

  install_taps = function()
    if taps_installed then return end
    assert(#run.taps == 0, 'previous partial tap installation')
    installing = true
    local specs = {
      {0x200000, 0x2fffff, 'port', bank_write},
      {0x300000, 0x31ffff, 'watchdog', watchdog_write},
      {0x3a0000, 0x3bffff, 'system', system_write},
      {0x3c0000, 0x3dffff, 'lspc', video_write},
      {0x400000, 0x7fffff, 'palette', palette_write},
    }
    local ok, why = pcall(function()
      for _, spec in ipairs(specs) do
        run.taps[#run.taps+1] = mem:install_write_tap(spec[1], spec[2], 'whpr_hw_' .. spec[3], guarded(spec[3], spec[4]))
      end
    end)
    installing = false
    if not ok then error(why) end
    taps_installed, taps_dirty = true, false
  end
  local function finish()
    if stopped then return end
    local ok, state = pcall(context)
    if not ok then
      observer_error('stop context', state)
      state = {frame=H.frame(), time=last_time or arm_time or 0, pc=0, sr=0}
    end
    if armed then
      local checked, why = pcall(check_watchdog, state)
      if not checked then observer_error('stop watchdog', why) end
      if vram then
        checked, why = pcall(vram.sample)
        if not checked then observer_error('stop VRAM', why) end
      end
    end
    local exception_report = {enabled=false}
    if exceptions then
      local completed, value = pcall(exceptions.finish)
      if completed then exception_report = value else observer_error('stop exceptions', value) end
    end
    -- Release taps while the address space still exists.
    stopped = true
    local tap_count = #run.taps
    local released, why = pcall(function()
      if run.handles.mapping then run.handles.mapping:unsubscribe() end
      if run.handles.reset then run.handles.reset:unsubscribe() end
      for _, tap in ipairs(run.taps) do tap:remove() end
      run.taps = {}
      run.handles.mapping, run.handles.reset = nil, nil
    end)
    -- Collect after the cleanup call returns and releases temporary tap refs.
    collectgarbage('collect')
    if not released then observer_error('stop cleanup', why) end
    -- Counts contain distinct frame-done observations.  Reading at stop does
    -- not add a completed frame, even when H.frame advanced for the exit task.
    state.kind, state.session = 'footer', session
    state.armed_frames, state.first_observed_frame, state.last_observed_frame = armed_frames, first_frame, last_frame
    state.counts, state.event_counts = counts, event_counts
    state.details_suppressed, state.overflow, state.observer_errors = suppressed, overflow, errors
    state.max_watchdog_gap_seconds, state.last_kick_time = max_watchdog_gap, last_kick
    state.last_bank_request, state.tap_count = last_bank_request, tap_count
    if banks then state.bank_sampling = banks.finish() end
    state.cpu_exceptions = exception_report
    emit(state, true)
    flush()
    local closed, result, why = pcall(function() return file:close() end)
    if not closed or not result then io_error(closed and why or result) end
  end

  local header = context()
  header.kind, header.schema, header.session, header.case, header.profile = 'header', 2, session, case, profile
  header.system, header.mame_version, header.arm_frame = machine.system.name, emu.app_version(), arm_frame
  header.tap_install_frame = install_frame
  header.watchdog_budget_seconds = WATCHDOG_BUDGET
  header.watchdog_budget_source = 'SNK NG.pdf Hardware 10: 100 ms kick budget'
  header.mame_mvs_watchdog_seconds = MAME_MVS_WATCHDOG
  header.watchdog_model = H.aes and 'AES: no watchdog device in MAME 0.276' or 'MVS: emulated watchdog'
  header.event_detail_limit, header.trace_line_limit, header.heartbeat_frames = DETAIL_LIMIT, LIMIT, HEARTBEAT
  header.mapping_gap_detail_limit = GAP_DETAIL_LIMIT
  header.frame_basis = 'drive.lua H.frame; armed_frames counts distinct frame_done observations'
  header.beam_basis = 'derived from MAME time_until_pos and screen periods; active-palette indicator uses 384x264 NTSC bounds'
  header.bank_contract = 'WHPR 8 MiB: word 0x2ffff0, selectors 0..6; observe all PORT writes'
  header.bank_sampling = 'seven words in each window per armed frame; pause after reset/remapping until a canonical valid bank request; not full ROM or between-frame coverage'
  header.cpu_exceptions_enabled = os.getenv('WHPR_HW_EXCEPTIONS') == '1'
  header.sprite_rom_tiles = tonumber(os.getenv('WHPR_HW_SPRITE_TILES'))
  header.startup_scope = 'native exceptions from observer registration; bus and bank contracts begin at arm_frame; no claim about instructions before registration'
  header.vram_writes_counter = 'all LSPC write bus transfers; vram_data_writes counts data-port transfers'
  header.scope = 'read-only bus/state observation; no physical hardware certification or VRAM timing guarantee'
  emit(header)
  flush()
  run.handles.stop = emu.add_machine_stop_notifier(finish)
  guarded('setup', function()
    local source = debug.getinfo(1, 'S').source:sub(2)
    local directory = source:match('^(.*[/\\])') or ''
    banks = dofile(directory .. 'hardware_banks.lua')(H, event, counts, os.getenv('WHPR_HW_PROGRAM'))
    if header.sprite_rom_tiles then
      vram = dofile(directory .. 'hardware_vram.lua')(H, event, counts, header.sprite_rom_tiles)
    end
    if header.cpu_exceptions_enabled then
      exceptions = dofile(directory .. 'hardware_exceptions.lua')(H, event, counts)
    end
    run.handles.mapping = mem:add_change_notifier(guarded('mapping change', mapping_change))
    run.handles.reset = emu.add_machine_reset_notifier(guarded('reset', reset))
    emu.register_frame_done(guarded('frame', frame_done))
    H.at(install_frame, guarded('tap installation', install_taps))
    H.at(arm_frame, guarded('arm', arm))
    if H.frame() >= install_frame then install_taps() end
    if H.frame() >= arm_frame then arm() end
  end)()
end

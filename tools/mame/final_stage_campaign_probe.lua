-- Diagnostic only: inspect Jack's ending countdown, optionally forcing the
-- twelfth Death Match arena. The override is disarmed once the stage loads.
return function(h)
  local source = debug.getinfo(1, 'S').source:sub(2)
  local directory = source:match('^(.*[/\\])') or ''
  local normal = os.getenv('WHPR_FINAL_MODE') == 'normal'
  dofile(directory .. (normal and 'normal_campaign.lua' or 'campaign_matrix.lua'))(h)
  local raw_wanted = os.getenv('WHPR_FINAL_STAGE')
  local wanted = raw_wanted and assert(tonumber(raw_wanted, 16),
    'final stage hex ID required') or nil
  assert(not wanted or wanted >= 0x15 and wanted <= 0x1c)
  local armed, done, arm_frame = false, false, 0
  local ending_start, countdown_writes, signal_writes = 0, 0, 0
  local handles = {}
  h.final_stage_probe_handles = handles
  local debugger, cursor
  if os.getenv('WHPR_CAMERA_TRACE') == '1' then
    h.at(10, function()
      debugger = assert(h.m.debugger, 'MAME debugger required for camera PC trace')
      debugger.visible_cpu = h.cpu
      local before = #debugger.consolelog
      debugger:command('bpset 28A66,b@10e216==C,{printf "JACK_CAMERA_PC prior=%X a6=%X dmflag=%X bank=%X",w@10820e,a6,b@105f00,b@105f02;g}')
      assert(#debugger.consolelog == before + 1 and
        debugger.consolelog[before + 1]:match('^Breakpoint .* set$'),
        'Jack camera breakpoint not installed')
      cursor = #debugger.consolelog
      debugger:command('g')
    end)
  end
  local function pool_state()
    local active, callbacks = 0, {}
    for slot = 0x109400, 0x10a200, 0x80 do
      if h.mem:read_u8(slot + 0x28) ~= 0 then
        active = active + 1
        local callback = h.mem:read_u32(slot + 4)
        callbacks[callback] = (callbacks[callback] or 0) + 1
      end
    end
    local values = {}
    for callback, count in pairs(callbacks) do
      values[#values + 1] = string.format('%06x:%d', callback, count)
    end
    table.sort(values)
    return active, table.concat(values, ',')
  end
  local function camera_state()
    local mem = h.mem
    return string.format(
      'layer208=%04x layer20e=%04x layer222=%04x layer244=%04x layer24e=%04x layer258=%08x layer264=%08x layer270=%08x layer27c=%08x mapped2f7800=%08x',
      mem:read_u16(0x108208), mem:read_u16(0x10820e),
      mem:read_u16(0x108222), mem:read_u16(0x108244),
      mem:read_u16(0x10824e), mem:read_u32(0x108258),
      mem:read_u32(0x108264), mem:read_u32(0x108270),
      mem:read_u32(0x10827c), mem:read_u32(0x2f7800))
  end
  if os.getenv('WHPR_POOL_RESET') == '1' then
    handles.pool = h.mem:install_write_tap(0x10b004, 0x10b005,
      'final_ending_pool_reset', function(_, data, mask)
        if h.cpu.state.CURPC.value == 0x11f88 and mask & 0xff00 ~= 0 and
            data >> 8 & 0xff == 7 and h.mem:read_u8(0x10e216) == 12 then
          local prior = h.mem:read_u16(0x107204)
          h.mem:write_u16(0x107204, 0x0048)
          print(string.format('WHPR_FINAL_STAGE event=pool_reset frame=%d pc=%06x prior=%04x new=%04x',
            h.frame(), h.cpu.state.CURPC.value, prior, h.mem:read_u16(0x107204)))
        end
      end)
  end
  if os.getenv('WHPR_DMFLAG_RESET') == '1' then
    handles.dmflag = h.mem:install_write_tap(0x10b004, 0x10b005,
      'final_ending_dmflag_reset', function(_, data, mask)
        if h.cpu.state.CURPC.value == 0x11f88 and mask & 0xff00 ~= 0 and
            data >> 8 & 0xff == 7 and h.mem:read_u8(0x10e216) == 12 then
          local prior = h.mem:read_u8(0x105f00)
          h.mem:write_u8(0x105f00, 0)
          print(string.format('WHPR_FINAL_STAGE event=dmflag_reset frame=%d pc=%06x prior=%02x new=%02x',
            h.frame(), h.cpu.state.CURPC.value, prior, h.mem:read_u8(0x105f00)))
        end
      end)
  end
  if os.getenv('WHPR_CAMERA_RESET_EARLY') == '1' then
    handles.camera_early = h.mem:install_write_tap(0x10b004, 0x10b005,
      'final_ending_camera_early', function(_, data, mask)
        if h.cpu.state.CURPC.value == 0x11f88 and mask & 0xff00 ~= 0 and
            data >> 8 & 0xff == 7 and h.mem:read_u8(0x10e216) == 12 then
          local prior = h.mem:read_u16(0x10820e)
          h.mem:write_u16(0x10820e, 0)
          print(string.format('WHPR_FINAL_STAGE event=camera_reset_early frame=%d pc=%06x prior=%04x new=%04x',
            h.frame(), h.cpu.state.CURPC.value, prior, h.mem:read_u16(0x10820e)))
        end
      end)
  end
  handles.stage = h.mem:install_write_tap(0x10b004, 0x10b005,
    'final_ending_stage_pool', function(_, data, mask)
      local pc = h.cpu.state.CURPC.value
      if mask & 0x00ff ~= 0 and data & 0xff == 0x1f and
          (pc == 0x28a54 or pc == 0x2acf4) and
          h.mem:read_u8(0x10e216) == 12 then
        if os.getenv('WHPR_CAMERA_RESET') == '1' and pc == 0x28a54 then
          local prior = h.mem:read_u16(0x10820e)
          h.mem:write_u16(0x10820e, 0)
          print(string.format('WHPR_FINAL_STAGE event=camera_reset frame=%d pc=%06x prior=%04x new=%04x',
            h.frame(), pc, prior, h.mem:read_u16(0x10820e)))
        end
        if os.getenv('WHPR_FG_RESET') == '1' and pc == 0x28a54 then
          local prior = h.mem:read_u32(0x10eb40)
          h.mem:write_u32(0x10eb40, 0)
          print(string.format('WHPR_FINAL_STAGE event=fg_reset frame=%d pc=%06x prior=%08x new=%08x',
            h.frame(), pc, prior, h.mem:read_u32(0x10eb40)))
        end
        print(string.format('WHPR_FINAL_STAGE event=stage1f_write frame=%d pc=%06x pool=%04x cursor=%04x countdown=%04x signal=%02x bank=%d dmflag=%02x %s',
          h.frame(), pc, h.mem:read_u16(0x107204),
          h.mem:read_u16(0x107200), h.mem:read_u16(0x10b076),
          h.mem:read_u8(0x10c283), h.mem:read_u8(0x105f02),
          h.mem:read_u8(0x105f00), camera_state()))
      end
    end)
  handles.countdown = h.mem:install_write_tap(0x10b076, 0x10b077,
    'final_ending_countdown', function(_, data, mask)
      if ending_start > 0 then
        countdown_writes = countdown_writes + 1
        if countdown_writes <= 4 or countdown_writes % 500 == 0 then
          print(string.format('WHPR_FINAL_STAGE event=countdown_write frame=%d pc=%06x prior=%04x data=%04x mask=%04x count=%d',
            h.frame(), h.cpu.state.CURPC.value, h.mem:read_u16(0x10b076),
            data, mask, countdown_writes))
        end
      end
    end)
  handles.signal = h.mem:install_write_tap(0x10c282, 0x10c283,
    'final_ending_signal', function(_, data, mask)
      if ending_start > 0 then
        signal_writes = signal_writes + 1
        if signal_writes <= 4 or signal_writes % 500 == 0 then
          print(string.format('WHPR_FINAL_STAGE event=signal_write frame=%d pc=%06x prior=%04x data=%04x mask=%04x count=%d',
            h.frame(), h.cpu.state.CURPC.value, h.mem:read_u16(0x10c282),
            data, mask, signal_writes))
        end
      end
    end)
  emu.register_frame_done(function()
    if debugger then
      local log = debugger.consolelog
      for i=cursor+1,#log do
        if log[i]:match('^JACK_CAMERA_PC ') then
          print(string.format('WHPR_FINAL_STAGE event=camera_pc frame=%d %s',
            h.frame(), log[i]))
        end
      end
      cursor = #log
    end
    local mem, f = h.mem, h.frame()
    local streak = mem:read_u8(0x10e216)
    local state, stage = mem:read_u8(0x10b004), mem:read_u8(0x10b005)
    if wanted and not armed and streak == 11 and state == 1 and stage == 0x1f then
      mem:write_u8(0x105f7f, wanted)
      mem:write_u8(0x105f7e, 0xa5)
      armed, arm_frame = true, f
      print(string.format('WHPR_FINAL_STAGE event=arm frame=%d wanted=%02x', f, wanted))
    elseif armed and not done and f > arm_frame and state == 2 and stage ~= 0x0b and stage ~= 0x1f then
      local bank = mem:read_u8(0x105f02)
      mem:write_u8(0x105f7e, 0)
      done = true
      print(string.format('WHPR_FINAL_STAGE event=loaded frame=%d wanted=%02x actual=%02x bank=%d fighter=%d opponent=%d',
        f, wanted, stage, bank, mem:read_u8(0x106004), mem:read_u8(0x106104)))
    end
    if ending_start == 0 and state == 7 and streak == 12 and
        mem:read_u8(0x10b408) == 0 then
      ending_start = f
    end
    if ending_start > 0 then
      local elapsed = f - ending_start
      if elapsed == 0 or elapsed == 1 or elapsed == 120 or
          elapsed == 500 or elapsed == 5000 or
          elapsed == 12000 or elapsed == 17000 then
        local active, callbacks = pool_state()
        print(string.format('WHPR_FINAL_STAGE event=ending_sample frame=%d elapsed=%d pc=%06x state=%d stage=%02x bank=%d rasok=%02x dmflag=%02x pool=%04x pool2=%04x active=%d callbacks=%s fg=%08x countdown=%04x signal=%02x countdown_writes=%d signal_writes=%d %s',
          f, elapsed, h.cpu.state.CURPC.value, state, stage,
          mem:read_u8(0x105f02), mem:read_u8(0x105f0d), mem:read_u8(0x105f00),
          mem:read_u16(0x107204), mem:read_u16(0x107206),
          active, callbacks, mem:read_u32(0x10eb40),
          mem:read_u16(0x10b076), mem:read_u8(0x10c283),
          countdown_writes, signal_writes, camera_state()))
      end
    end
  end)
end

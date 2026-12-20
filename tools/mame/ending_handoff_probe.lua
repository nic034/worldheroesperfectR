-- Read-only detail around the final Death Match VBlank bank handoff.
-- Uses the strict campaign driver unchanged; this probe only adds RAM/tap logs.
return function(h)
  local mem = h.mem
  local taps = {}
  h.ending_handoff_probe_taps = taps
  local first_twelve = nil
  local debugger, cursor
  local function line(tag, extra)
    print(string.format(
      'WHPR_HANDOFF event=%s frame=%d pc=%06x a6=%06x rasok=%02x dmflag=%02x state=%d stage=%02x bank=%d streak=%d players=%d %s',
      tag, h.frame(), h.cpu.state.CURPC.value, h.cpu.state.A6.value,
      mem:read_u8(0x105f0d), mem:read_u8(0x105f00),
      mem:read_u8(0x10b004), mem:read_u8(0x10b005), mem:read_u8(0x105f02),
      mem:read_u8(0x10e216), mem:read_u8(0x10b408), extra or ''))
  end
  taps.streak = mem:install_write_tap(0x10e216, 0x10e217, 'handoff_streak',
    function(_, data, mask)
      if mask & 0xff00 ~= 0 and data >> 8 & 0xff == 12 then
        first_twelve = h.frame()
        line('streak12_write', string.format('data=%04x mask=%04x', data, mask))
      end
    end)
  taps.rasok = mem:install_write_tap(0x105f0c, 0x105f0d, 'handoff_rasok',
    function(_, data, mask)
      if first_twelve then
        line('rasok_write', string.format('data=%04x mask=%04x', data, mask))
      end
    end)
  taps.state = mem:install_write_tap(0x10b004, 0x10b005, 'handoff_state',
    function(_, data, mask)
      if first_twelve or mem:read_u8(0x10e216) >= 11 then
        line('state_write', string.format('data=%04x mask=%04x', data, mask))
      end
    end)
  taps.bank = mem:install_write_tap(0x2ffff0, 0x2fffff, 'handoff_bank',
    function(address, data, mask)
      if first_twelve then
        line('bank_write', string.format('address=%06x data=%04x mask=%04x',
          address, data, mask))
      end
    end)
  emu.register_frame_done(function()
    if debugger then
      local log = debugger.consolelog
      for i=cursor+1,#log do
        local entry = log[i]
        if entry:match('^ENDING_HOOK ') then
          print(string.format('WHPR_HANDOFF event=hook frame=%d %s', h.frame(), entry))
        end
      end
      cursor = #log
    end
    if first_twelve and h.frame() <= first_twelve + 4 then
      line('frame_done')
    end
  end)
  h.at(10, function()
    debugger = assert(h.m.debugger, 'MAME debugger required for hook PC')
    debugger.visible_cpu = h.cpu
    local before = #debugger.consolelog
    debugger:command('bpset 108f4,1,{printf "ENDING_HOOK a6=%X dm=%X pc=%X rasok=%X state=%X stage=%X streak=%X",a6,b@105f02,pc,b@105f0d,b@10b004,b@10b005,b@10e216;g}')
    assert(#debugger.consolelog == before + 1 and
      debugger.consolelog[before + 1]:match('^Breakpoint .* set$'),
      'ending hook breakpoint not installed')
    cursor = #debugger.consolelog
    debugger:command('g')
  end)
  local source = debug.getinfo(1, 'S').source:sub(2)
  local directory = source:match('^(.*[/\\])') or ''
  dofile(directory .. 'campaign_matrix.lua')(h)
end

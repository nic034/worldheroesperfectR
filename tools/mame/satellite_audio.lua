-- Trace the physical sound-command lane and the YM2610 ADPCM-A register bank.
return function(h, output)
  local cpu = assert(h.m.devices[':audiocpu'])
  local io_space = cpu.spaces.io
  local file = assert(io.open(output .. '/satellite-audio.csv', 'w'))
  local taps, address = {}, nil
  local function event(kind, value, register)
    if h.mem:read_u8(0x10b005) ~= 0x1a then return end
    file:write(('%d,%.9f,%s,%02x,%s\n'):format(h.frame(), h.m.time:as_double(),
      kind, value, register and ('%02x'):format(register) or ''))
  end
  file:write('frame,time,event,value,register\n')
  taps[1] = h.mem:install_write_tap(0x320000, 0x320001, 'beam-command', function(_, data, mask)
    if mask & 0xff00 ~= 0 then event('send', data >> 8) end
  end)
  taps[2] = io_space:install_read_tap(0, 0xffff, 'beam-latch', function(port, data)
    if port & 0xff == 0 then event('latch', data) end
  end)
  taps[3] = io_space:install_write_tap(0, 0xffff, 'beam-io', function(port, data)
    port = port & 0xff
    if port == 0x0c then
      event('reply', data)
    elseif port == 6 then
      address = data
    elseif port == 7 and address then
      event('adpcm_a', data, address)
    end
  end)
  taps[4] = cpu.spaces.program:install_write_tap(0xfd4b, 0xfd4b, 'beam-dispatch', function(_, data)
    event('dispatch', data)
  end)
  local stop = emu.add_machine_stop_notifier(function() assert(file:close()) end)
  _G.whpr_satellite_audio = {taps, stop}
end

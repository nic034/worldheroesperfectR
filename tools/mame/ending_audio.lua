-- Normal campaign plus read-only ending sound traffic. Use with -wavwrite.
return function(h)
  local source = debug.getinfo(1, 'S').source:sub(2)
  local directory = source:match('^(.*[/\\])') or ''
  dofile(directory .. 'normal_campaign.lua')(h)

  local output = assert(os.getenv('WHPR_ENDING_AUDIO_CSV'), 'audio CSV required')
  local file = assert(io.open(output, 'w'))
  assert(file:write('frame,time,event,value,register\n'))
  local audio = assert(h.m.devices[':audiocpu'], 'Z80 audio CPU required')
  local io_space = audio.spaces.io
  local address, taps = nil, {}
  local function ending()
    local state = h.mem:read_u8(0x10b004)
    return (state == 7 or state == 5) and h.mem:read_u8(0x10b408) == 0
  end
  local function emit(kind, value, register)
    if not ending() then return end
    assert(file:write(string.format('%d,%.9f,%s,%02x,%s\n',
      h.frame(), h.m.time:as_double(), kind, value & 0xff,
      register and string.format('%02x', register & 0xff) or '')))
  end
  taps[1] = h.mem:install_write_tap(0x320000, 0x320001, 'ending_send', function(_, data, mask)
    if mask & 0xff00 ~= 0 then emit('send', data >> 8) end
  end)
  taps[2] = io_space:install_read_tap(0x0000, 0xffff, 'ending_latch', function(port, data)
    if port & 0xff == 0 then emit('latch', data) end
  end)
  taps[3] = io_space:install_write_tap(0x0000, 0xffff, 'ending_ym', function(port, data)
    port = port & 0xff
    if port == 4 then address = data & 0xff
    elseif port == 5 and address == 0x28 and data & 0xf0 ~= 0 then
      emit('fm_keyon', data, address)
    end
  end)
  local stop = emu.add_machine_stop_notifier(function() assert(file:close()) end)
  h.ending_audio_handles = {taps=taps, stop=stop}
end

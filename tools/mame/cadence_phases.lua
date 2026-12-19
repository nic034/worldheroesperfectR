-- Optional read-only bus trace. Times are emulated 68000 cycles, not host time.
-- An ACK-to-floor-write interval is only a partial IRQ duration.
return function(h, output)
  local cpu, mem = h.cpu, h.mem
  local address = emu.item(h.m.devices[':spritegen'].items['0/m_vram_offset'])
  local csv = assert(io.open(output .. '/cadence-phases.csv', 'w'))
  csv:write('segment,frame,cycle,event,pc,interrupted_pc,irq_id\n')
  local events, pending, serial = {}, nil, 0
  local function event(kind, pc, interrupted, id)
    events[#events + 1] = {
      time = h.m.time:as_double(), kind = kind, pc = pc,
      interrupted = interrupted or 0, id = id or 0,
    }
  end
  local function ack(data, pc, interrupted)
    if data == 2 then
      pending = nil
      serial = serial + 1
      event('raster_ack', pc, interrupted, serial)
      if pc == 0x10ea80 then pending = serial end
    elseif data == 4 then
      event('video_ack', pc, interrupted)
    end
  end
  local tap = mem:install_write_tap(0x3c0002, 0x3c0003, 'whpr-cadence-phase-floor', function()
    if not pending or ((cpu.state.SR.value >> 8) & 7) ~= 2 then return end
    if address:read(0) ~= 0x8432 then return end
    local pc = cpu.state.CURPC.value
    if (pc >= 0x10ea80 and pc < 0x10eb40) or (pc >= 0x2f8800 and pc < 0x2fa000)
        or pc == 0x2f2c0 then
      event('floor_write', pc, 0, pending)
      pending = nil
    end
  end)
  local function flush(segment, frame, start)
    if start then
      for _, row in ipairs(events) do
        csv:write(string.format('%d,%d,%d,%s,%x,%x,%d\n', segment, frame,
          math.floor((row.time - start) * 12000000 + 0.5), row.kind, row.pc, row.interrupted, row.id))
      end
    else
      -- A write from an interval excluded by the cadence observer must not
      -- be attributed to an observed IRQ.
      pending = nil
    end
    events = {}
  end
  local stop = emu.add_machine_stop_notifier(function() assert(csv:close()) end)
  return {
    ack = ack,
    update = function() event('update', 0xe7b2) end,
    flush = flush,
    tap = tap, stop = stop,
  }
end

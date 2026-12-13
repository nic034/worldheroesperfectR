-- Verify both HUD clock reveals in the established accelerated Continue replay.
return function(h)
  local script = debug.getinfo(1, 'S').source:sub(2)
  local directory = assert(script:match('^(.*[/\\])'))
  dofile(directory .. 'hardware_continue.lua')(h)

  local mem = h.mem
  local vram = emu.item(h.m.devices[':spritegen'].items['0/m_videoram'])
  local rounds, round = {}, nil
  local routes = {}
  h.on_continue_phase = function(phase)
    if phase == 'fight_first' or phase == 'fight_return' then routes[phase] = round end
  end
  emu.register_frame_done(function()
    local bank = mem:read_u8(0x105f02)
    local active = mem:read_u8(0x10b004) == 2 and bank >= 2 and bank <= 6
      and mem:read_u8(0x105f00) == 1
    if not active then
      round = nil
      return
    end

    local frame = h.frame()
    local time = mem:read_u16(0x105f04)
    local ready = mem:read_u8(0x105f82) == 0xa5
    if not round then
      round = {}
    end
    local cell = mem:read_u8(0x10b40f) == 0 and 0x7263 or 0x7261
    local first, middle, last = vram:read(cell), vram:read(cell + 32), vram:read(cell + 64)
    local clock = first & 0xf000 == 0xd000 and middle & 0xf000 == 0xd000 and last & 0xf000 == 0xd000
    -- The stage loader can retain the previous round's ready byte before
    -- B2_TINIT resets both the clock and its visibility latch.
    if time == 0x0200 and not ready and not round.stage then
      round.stage = mem:read_u8(0x10b005)
      rounds[#rounds + 1] = round
    end
    if round.stage and time == 0x0199 and not round.first_199 then round.first_199 = frame end
    if round.stage and ready and not round.ready then round.ready = frame end
    -- Check the tile identifiers as well as the palette. Seeing the clock
    -- palette by itself cannot establish which digits the game printed.
    if clock and not round.ready then round.early = true end
    if clock and not round.drawn then
      round.drawn = frame
      round.first_digits = first == 0xd7cd and middle == 0xd7e5 and last == 0xd7e5
    end
    if time == 0x0198 and first == 0xd7cd and middle == 0xd7e5 and last == 0xd7e4 then round.next_tick = true end
  end)

  h.whpr_round_clock_stop = emu.add_machine_stop_notifier(function()
    local pass = routes.fight_first and routes.fight_first.stage and routes.fight_return
      and routes.fight_return.stage and routes.fight_first ~= routes.fight_return
    for i, intro in ipairs(rounds) do
      local route = intro == routes.fight_first and 'first' or intro == routes.fight_return and 'return' or 'intermediate'
      local ok = intro.stage >= 0x15 and intro.stage <= 0x1c and intro.first_199 and intro.ready and intro.drawn and intro.first_digits
        and intro.next_tick and not intro.early and intro.first_199 < intro.ready and intro.drawn >= intro.ready
        and intro.drawn <= intro.ready + 1
      print(('CONTINUE_CLOCK round=%d route=%s stage=%02x internal_199=%s ready=%s drawn=%s next_tick=%s %s'):format(
        i, route, intro.stage, tostring(intro.first_199), tostring(intro.ready), tostring(intro.drawn),
        tostring(intro.next_tick == true), ok and 'PASS' or 'FAIL'))
      pass = pass and ok
    end
    print(('CONTINUE_CLOCK_RESULT %s rounds=%d'):format(pass and 'PASS' or 'FAIL', #rounds))
  end)
end

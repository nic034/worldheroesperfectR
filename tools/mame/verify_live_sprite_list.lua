-- Read the active list after the renderer has built it for the current beam line.
-- Uses the existing close-range fight fixture, without changing its input timing.
return function(h)
  local mem = h.mem
  local screen = h.m.screens[':screen']
  local vram = emu.item(h.m.devices[':spritegen'].items['0/m_videoram'])
  local stage = assert(tonumber(assert(os.getenv('S')), 16))
  local sink = assert(io.open(assert(os.getenv('OUT')) .. '/live_sprite_list.tsv', 'w'))
  sink:write('frame\tline\teligible\tfirst_omitted\tomitted_slots_100_244\n')
  local tested, aligned, over, player_band, peak = 0, 0, 0, 0, 0
  local peaks = {}
  local function check_line(line)
    local frame = h.frame()
    if mem:read_u8(0x10b005) ~= stage or mem:read_u8(0x105f02) < 2 or
       mem:read_u8(0x10b004) ~= 2 or mem:read_u8(0x10c120) ~= 0 then return end
    if line < 16 or line >= 240 then return end
    local base = (line & 1) == 0 and 0x8600 or 0x8680
    local y, height, count, omitted = 0, 0, 0, 0
    local matches, first = true, nil
    for slot = 0, 380 do
      local control = vram:read(0x8200 + slot)
      if control & 0x40 == 0 then y, height = (512 - (control >> 7)) & 511, control & 63 end
      if height > 0 and (height >= 32 or ((line - y) & 511) < height * 16) then
        count = count + 1
        if count <= 96 then
          if vram:read(base + count - 1) ~= slot then matches = false end
        else
          first = first or slot
          if slot >= 100 and slot <= 244 then omitted = omitted + 1 end
        end
      end
    end
    tested = tested + 1
    if matches and count < 96 and vram:read(base + count) ~= 0 then matches = false end
    if not matches then return end  -- SCB3 can change after the list was formed.
    aligned = aligned + 1
    if count > 96 then
      over = over + 1
      if omitted > 0 then player_band = player_band + 1 end
      peak = math.max(peak, count)
      sink:write(string.format('%d\t%d\t%d\t%d\t%d\n', frame, line, count, first, omitted))
      if not peaks[count] then peaks[count] = {frame, line} end
    end
  end

  local first_frame = tonumber(os.getenv('WHPR_BEAM_FIRST') or '3090')
  local frame_count = tonumber(os.getenv('WHPR_BEAM_FRAMES') or '48')
  assert(first_frame >= 1 and frame_count >= 1)
  h.at(first_frame, function()
    local sampler = coroutine.create(function()
      for _ = 1, frame_count do
        for line = 16, 239 do
          emu.wait(screen:time_until_pos(line, 32))
          check_line(line)
        end
      end
    end)
    local ok, err = coroutine.resume(sampler)
    assert(ok, err)
  end)
  _G.whpr_live_list = emu.add_machine_stop_notifier(function()
    sink:close()
    local example = peaks[peak] or {0, 0}
    print(string.format('LIVE_SPRITES samples=%d aligned=%d full_and_truncated=%d player_band_lines=%d peak=%d frame=%d line=%d',
        tested, aligned, over, player_band, peak, example[1], example[2]))
  end)
  dofile(assert(os.getenv('WHPR_FINE_SCRIPT')))(h)
end

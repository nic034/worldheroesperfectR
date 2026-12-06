-- Read back the Neo Geo LSPC state without touching its CPU-facing ports.
-- Model mame0276 set_videoram_* and video_register_w, including upper-bank
-- mirroring and the unchanged bank bit on automatic address updates.
return function(h, event, counts, tile_count)
  assert(tile_count > 0 and tile_count % 1 == 0, 'invalid sprite ROM capacity')
  local items = h.m.devices[':spritegen'].items
  local ram = emu.item(assert(items['0/m_videoram']))
  local offset = emu.item(assert(items['0/m_vram_offset']))
  local modulo = emu.item(assert(items['0/m_vram_modulo']))
  local expected, dirty, pointer, step
  local function hardware_list(a) return a >= 0x8600 and a < 0x8700 end
  local function normalize(a) return a & 0x8000 ~= 0 and a & 0x87ff or a end
  local regions = {
    {0x6fff, 'scb1'}, {0x74ff, 'fix'}, {0x7fff, 'lower_other'},
    {0x81ff, 'scb2'}, {0x83ff, 'scb3'}, {0x85ff, 'scb4'}, {0x87ff, 'upper_other'},
  }
  for _, region in ipairs(regions) do counts['vram_writes_' .. region[2]] = 0 end
  counts.vram_audit_samples, counts.vram_words_compared, counts.vram_sprite_lists_checked = 0, 0, 0
  counts.vram_address_checks, counts.vram_tiles_checked = 0, 0
  counts.vram_dirty_words_compared = 0

  local function seed()
    expected, dirty = {}, {}
    for a = 0, 0x87ff do
      if not hardware_list(a) then expected[a] = ram:read(a) end
    end
    pointer, step = offset:read(0), modulo:read(0)
  end

  local function check_address()
    counts.vram_address_checks = counts.vram_address_checks + 1
    local actual, actual_step = offset:read(0), modulo:read(0)
    if actual ~= pointer or actual_step ~= step then
      event('VRAM_ADDRESS_MISMATCH', {expected_offset=pointer, actual_offset=actual,
        expected_modulo=step, actual_modulo=actual_step})
      pointer, step = actual, actual_step
    end
  end

  local function write(x)
    local reg = x.register
    if reg > 0x3c0004 or x.mask == 0x00ff then return end
    local data = x.mask == 0xff00 and x.value * 0x101 or x.data
    check_address()
    if reg == 0x3c0000 then
      pointer = normalize(data)
    elseif reg == 0x3c0004 then
      step = data
    else
      if not hardware_list(pointer) then
        expected[pointer] = data
        dirty[pointer] = true
        for _, region in ipairs(regions) do
          if pointer <= region[1] then
            local key = 'vram_writes_' .. region[2]
            counts[key] = counts[key] + 1
            break
          end
        end
      end
      pointer = normalize((pointer & 0x8000) | ((pointer + step) & 0x7fff))
    end
  end

  local function check_recent_writes()
    local first, mismatch_count = nil, 0
    for a in pairs(dirty) do
      local actual, word = ram:read(a), expected[a]
      counts.vram_dirty_words_compared = counts.vram_dirty_words_compared + 1
      if actual ~= word then
        mismatch_count = mismatch_count + 1
        if not first or a < first.vram_address then first = {vram_address=a, expected=word, actual=actual} end
      end
    end
    if first then
      first.different_words, first.sample = mismatch_count, 'last_frame_writes'
      event('VRAM_READBACK_MISMATCH', first)
    end
    dirty = {}
  end

  local function sample()
    check_address()
    counts.vram_audit_samples = counts.vram_audit_samples + 1
    local mismatch_count, first = 0, nil
    for a = 0, 0x87ff do
      local word = expected[a]
      if word ~= nil then
        local actual = ram:read(a)
        if actual ~= word then
          mismatch_count = mismatch_count + 1
          first = first or {vram_address=a, expected=word, actual=actual}
        end
      end
    end
    counts.vram_words_compared = counts.vram_words_compared + 0x8700
    if first then
      first.different_words, first.sample = mismatch_count, 'full'
      event('VRAM_READBACK_MISMATCH', first)
    end

    for _, base in ipairs({0x8600, 0x8680}) do
      counts.vram_sprite_lists_checked = counts.vram_sprite_lists_checked + 1
      for i = 0, 95 do
        local strip = ram:read(base + i) & 0x1ff
        if strip >= 381 then
          event('SPRITE_LIST_INDEX', {vram_address=base+i, sprite=strip})
          break
        end
      end
    end
    local rows, bad_tile = 0, nil
    for strip = 0, 380 do
      local control = ram:read(0x8200 + strip)
      if control & 0x40 == 0 then rows = math.min(control & 0x3f, 32) end
      for row = 0, rows - 1 do
        local a = 64 * strip + 2 * row
        local attr = ram:read(a + 1)
        local tile = ram:read(a) | ((attr & 0xf0) << 12)
        local animation_mask = attr & 8 ~= 0 and 7 or attr & 4 ~= 0 and 3 or 0
        local last_tile = tile | animation_mask
        counts.vram_tiles_checked = counts.vram_tiles_checked + 1
        if not bad_tile and last_tile >= tile_count then
          bad_tile = {vram_address=a, sprite=strip, row=row, tile=tile, max_animation_tile=last_tile, capacity=tile_count}
        end
      end
    end
    if bad_tile then event('SPRITE_TILE_RANGE', bad_tile) end
  end

  return {seed=seed, write=write, check_recent_writes=check_recent_writes, sample=sample}
end

-- Sample sprite-list demand and tile addresses around the round transitions.
return function(h, directory)
  local vram = emu.item(h.m.devices[':spritegen'].items['0/m_videoram'])
  local report = assert(io.open(directory .. '/sprites.tsv', 'w'))
  report:write('phase\tsamples\tpeak_per_line\tframes_over_96\tframes_with_high_tiles\tmax_tile\n')
  local phases = {}
  local previous, age
  local wanted = {intro = true, combat = true, compte = true, resultat = true, bonus = true,
    ['data-save'] = true, ['game-over'] = true, ['best-heroes'] = true}

  local function frame(phase)
    if previous ~= phase then previous, age = phase, 0 else age = age + 1 end
    if not wanted[phase] or (age >= 24 and age % 8 ~= 0) then return end
    local stats = phases[phase]
    if not stats then
      stats = {samples = 0, peak = 0, overflow = 0, high = 0, tile = 0}
      phases[phase] = stats
    end
    local height, y, full_height, max_tile = 0, 0, 0, 0
    local edges = {}
    local function range(first, last)
      edges[first] = (edges[first] or 0) + 1
      edges[last] = (edges[last] or 0) - 1
    end
    for sprite = 0, 380 do
      local control = vram:read(0x8200 + sprite)
      if control & 0x40 == 0 then height, y = control & 0x3f, (512 - (control >> 7)) & 0x1ff end
      if height >= 32 then
        full_height = full_height + 1
      elseif height > 0 then
        local bottom = y + 16 * height
        range(y, math.min(512, bottom))
        if bottom > 512 then range(0, bottom - 512) end
      end
      for row = 0, math.min(height, 32) - 1 do
        local address = 64 * sprite + 2 * row
        local attributes = vram:read(address + 1)
        local tile = vram:read(address) | ((attributes & 0xf0) << 12)
        local animation_mask = attributes & 8 ~= 0 and 7 or attributes & 4 ~= 0 and 3 or 0
        max_tile = math.max(max_tile, tile | animation_mask)
      end
    end
    local peak, demand = 0, full_height
    for line = 0, 239 do
      demand = demand + (edges[line] or 0)
      if line >= 16 then peak = math.max(peak, demand) end
    end
    stats.samples = stats.samples + 1
    stats.peak = math.max(stats.peak, peak)
    stats.tile = math.max(stats.tile, max_tile)
    if peak > 96 then stats.overflow = stats.overflow + 1 end
    if max_tile >= 0x80000 then stats.high = stats.high + 1 end
  end

  local function finish()
    local names = {}
    for name in pairs(phases) do names[#names + 1] = name end
    table.sort(names)
    for _, name in ipairs(names) do
      local data = phases[name]
      report:write(string.format('%s\t%d\t%d\t%d\t%d\t%05x\n', name,
        data.samples, data.peak, data.overflow, data.high, data.tile))
    end
    report:close()
  end
  return {frame = frame, finish = finish}
end

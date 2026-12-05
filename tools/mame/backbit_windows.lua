-- Identify the actual 68000 ROM window at each VBL, independently of DMACT.
return function(h, program_path, banks, directory)
  local file = assert(io.open(program_path, 'rb'))
  local program = file:read('*a')
  file:close()
  local size = 0x100000
  assert(#program == 8 * size or #program == 9 * size)
  local offsets = {0, 0x1010, 0x4220a, 0x64fc0, 0xfa920, 0xfb32a, 0xfeb48}
  local signatures = {}
  for selector = 0, #program // size - 2 do
    local signature = {}
    local base = (selector + 1) * size
    for _, offset in ipairs(offsets) do
      local lo, hi = program:byte(base + offset + 1, base + offset + 2)
      signature[#signature + 1] = string.char(hi, lo)
    end
    local key = table.concat(signature)
    assert(signatures[key] == nil, 'ROM windows share a fingerprint')
    signatures[key] = selector
  end

  local mem = h.mem
  local observed, resets, problems = 0, 0, 0
  local active, prior
  local combat_start
  local trace = assert(io.open(directory .. '/combat.csv', 'w'))
  trace:write('frame,relative,phase,x1,y1,x2,y2,life1,life2,state1,state2,attack1,attack2,count,camera\n')
  local notifier = emu.add_machine_reset_notifier(function()
    if active then resets = resets + 1 end
  end)
  local function frame(phase, opened)
    if not opened then return end
    active = true
    local signature = {}
    for _, offset in ipairs(offsets) do
      signature[#signature + 1] = string.pack('>I2', mem:read_u16(0x200000 + offset))
    end
    local bank = signatures[table.concat(signature)]
    local declared = mem:read_u8(0x105f02)
    local stage = mem:read_u8(0x10b005)
    if phase == 'combat' and not combat_start then combat_start = h.frame() end
    if combat_start then
      trace:write(string.format('%d,%d,%s,%04x,%04x,%04x,%04x,%02x,%02x,%02x,%02x,%04x,%04x,%02x,%04x\n',
        h.frame(), h.frame() - combat_start, phase, mem:read_u16(0x100002), mem:read_u16(0x100000),
        mem:read_u16(0x100102), mem:read_u16(0x100100), mem:read_u8(0x10600c), mem:read_u8(0x10610c),
        mem:read_u8(0x106026), mem:read_u8(0x106126), mem:read_u16(0x106050), mem:read_u16(0x106150),
        mem:read_u8(0x105f06), mem:read_u16(0x10b010)))
    end
    local detail = string.format('%s stage=%02x active=%d window=%s', phase, stage, declared, tostring(bank))
    if prior ~= detail then print(string.format('WINDOW f%d %s', h.frame(), detail)); prior = detail end
    local expected
    if phase == 'mode-select' then
      expected = 1
    elseif phase == 'intro' or phase == 'combat' or phase == 'compte' or phase == 'resultat' or phase == 'bonus' then
      expected = banks[stage]
      if declared ~= expected then problems = problems + 1 end
    elseif phase == 'data-save' or phase == 'game-over' or phase == 'best-heroes' then
      expected = 0
    end
    if expected then
      observed = observed + 1
      if bank ~= expected then problems = problems + 1 end
    end
  end

  local function finish(expect)
    trace:close()
    print(string.format('WINDOW_SUMMARY samples=%d mismatches=%d resets=%d', observed, problems, resets))
    expect(notifier and observed > 0, 'bank observation missing')
    expect(resets == 0, 'machine reset after mode selection')
    expect(problems == 0, 'wrong program window during a game phase')
  end
  return {frame = frame, finish = finish}
end

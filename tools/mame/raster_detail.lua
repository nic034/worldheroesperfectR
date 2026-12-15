-- Measure the floor coordinate one scanline after each raster IRQ. Also check
-- the first main-loop VRAM access after the IRQ changes the LSPC address.
local IRQ_ACK = 0x10ea80
local FLOOR_X = 0x8432
local TABLE_START = 0x108600
local TABLE_END = TABLE_START + 80 * 2
local CPU_CLOCK = 12000000
local RELOAD_PC = 0x10e932
local PAIRED_FLOOR_WRITE = 0x2f2c0
local PAIRED_RELOAD = 0x0301

return function(h, combat)
  local mem, cpu = h.mem, h.cpu
  local stage = combat and combat.stage or assert(tonumber(assert(os.getenv('S')), 16))
  local packed_palettes = os.getenv('WHPR_PACKED_PALETTES') == '1'
  local first_packed_palette = ({[0x17] = 0xcd, [0x18] = 0xd0})[stage]
  local paired_stage_bank = stage == 0x15 or stage == 0x1c or stage == 0x19 or stage == 0x1a or stage == 0x1b
  local packed_object_tail = paired_stage_bank or stage == 0x16 or first_packed_palette ~= nil
  local reserved_palette_writes = 0
  if _G.whpr_raster_run then
    _G.whpr_raster_run.reset = true
    h.m:exit()
    return
  end
  local run = {}
  _G.whpr_raster_run = run
  local spritegen = h.m.devices[':spritegen']
  local vram = emu.item(spritegen.items['0/m_videoram'])
  local address = emu.item(spritegen.items['0/m_vram_offset'])
  local decor = os.getenv('WHPR_DECOR_RASTER_DIR')
  local dir = decor or assert(os.getenv('OUT'))
  local first = decor and assert(tonumber(os.getenv('T'))) or 2201
  local last = decor and first + 1020 or math.huge
  local summary = assert(io.open(dir .. '/raster.tsv', 'w'))
  local errors = assert(io.open(dir .. '/floor_errors.tsv', 'w'))
  local resumes = assert(io.open(dir .. '/vram_resume_errors.tsv', 'w'))

  summary:write('pc\tsr\tsamples\tskipped\tbad_gt2\tmax_px\n')
  errors:write('frame\tline\tpc\tsr\tactual_x\texpected_x\terror_px\twritten\tusp\n')
  resumes:write('frame\tline\tinterrupted_pc\taccess_pc\taccess\texpected_address\tactual_address\n')

  local taps, counts, bad_frames, measured_frames = {}, {}, {}, {}
  run.taps = taps
  local sample, pending
  local samples, skipped, errors_gt2, max_error, bad_a6 = 0, 0, 0, 0, 0
  local outside_table, outside_table_writes = 0, 0
  local address_writes, data_accesses, bad_resumes = 0, 0, 0
  local reloads, max_write_cycles = {}, 0
  local unmeasured_samples, paired_rows = 0, 0

  local function cpu_cycles(seconds)
    return math.floor(seconds * CPU_CLOCK + 0.5)
  end

  local function active()
    if combat and not combat.active() then return false end
    local bank = mem:read_u8(0x105f02)
    local frame = h.frame()
    return (combat or (frame >= first and frame <= last)) and bank >= 2 and bank <= 7
      and mem:read_u8(0x10b005) == stage and mem:read_u8(0x10b004) == 2
      and mem:read_u8(0x10c120) == 0
  end

  local function finish_line(line, paired)
    local step = paired and 1 or 0
    local written = line.written and not paired
    local actual = vram:read(FLOOR_X) >> 7
    local expected = (paired and line.paired_expected or line.expected) >> 7
    local delta = math.abs(actual - expected)
    delta = math.min(delta, 512 - delta)
    local key = string.format('%06x\t%04x', line.pc, line.sr)
    local bin = counts[key] or {0, 0, 0, 0}
    counts[key] = bin
    samples = samples + 1
    measured_frames[line.frame] = true
    bin[1] = bin[1] + 1
    if paired then
      paired_rows = paired_rows + 1
    elseif not written then
      skipped = skipped + 1
      bin[2] = bin[2] + 1
    end
    if delta > 2 then
      errors_gt2 = errors_gt2 + 1
      bin[3] = bin[3] + 1
      errors:write(string.format('%d\t%d\t%06x\t%04x\t%d\t%d\t%d\t%d\t%06x\n',
        line.frame, line.scanline + step, line.pc, line.sr, actual, expected, delta, written and 1 or 0, line.usp + 2 * step))
    end
    if delta > 8 then bad_frames[line.frame] = true end
    max_error = math.max(max_error, delta)
    bin[4] = math.max(bin[4], delta)
  end

  local function resume_access(kind, pc)
    if not pending then return end
    local level = (cpu.state.SR.value >> 8) & 7
    -- The low-ROM main loop may explicitly mask IRQs to level 7.
    if level ~= 0 and (level ~= 7 or pc >= 0x100000) then return end
    if kind == 'address' then
      address_writes = address_writes + 1
    else
      data_accesses = data_accesses + 1
      local actual = address:read(0)
      if actual ~= pending.address then
        bad_resumes = bad_resumes + 1
        resumes:write(string.format('%d\t%d\t%06x\t%06x\t%s\t%04x\t%04x\n',
          pending.frame, pending.scanline, pending.pc, pc, kind, pending.address, actual))
      end
    end
    pending = nil
  end

  taps[1] = mem:install_write_tap(0x3c000c, 0x3c000d, 'detail_ack', function(_, data, mask)
    if (data & mask & 2) == 0 or cpu.state.CURPC.value ~= IRQ_ACK then return end
    local frame = h.frame()
    local now = h.m.time:as_double()
    local scanline = (mem:read_u16(0x3c0006) >> 7) - 0xf8
    if sample and sample.expected then
      if sample.frame == frame and scanline == sample.scanline + sample.step then
        finish_line(sample, false)
        if sample.paired_expected then finish_line(sample, true) end
      else
        -- No next-line observation: this coordinate was not measured. Keep
        -- the gap visible instead of counting it as a correct floor position.
        unmeasured_samples = unmeasured_samples + 1
      end
    end
    sample = nil
    if not active() or scanline < 24 or scanline >= 239 then return end
    local usp = cpu.state.USP.value
    local paired = mem:read_u16(0x108532) == PAIRED_RELOAD
    local source = usp + (paired and 2 or 0)
    local in_table = usp >= TABLE_START and source < TABLE_END and (usp & 1) == 0
    if not in_table then outside_table = outside_table + 1 end
    local sp = cpu.state.SP.value
    if cpu.state.A6.value ~= 0x108000 then bad_a6 = bad_a6 + 1 end
    sample = {
      frame = frame, time = now, scanline = scanline, usp = usp, pc = mem:read_u32(sp + 2),
      sr = mem:read_u16(sp), expected = in_table and mem:read_u16(usp) or nil, address = address:read(0),
      step = paired and 2 or 1,
      paired_expected = paired and in_table and mem:read_u16(source) or nil,
    }
  end)
  taps[2] = mem:install_write_tap(0x3c0000, 0x3c0001, 'detail_address', function()
    resume_access('address', cpu.state.CURPC.value)
  end)
  taps[3] = mem:install_write_tap(0x3c0002, 0x3c0003, 'detail_data', function(_, data, mask)
    local pc = cpu.state.CURPC.value
    resume_access('write', pc)
    if packed_palettes and packed_object_tail and (mask & 0xff00) ~= 0 then
      local attr, palette = address:read(0), (data >> 8) & 0xff
      if attr < 0x8000 and attr % 2 == 1
         and ((first_packed_palette and palette >= first_packed_palette and palette <= 0xd6) or
              ((paired_stage_bank or stage == 0x16) and palette >= 0xee and palette <= 0xef) or
              (palette >= 0xf7 and palette <= 0xfc)) and active() then
        reserved_palette_writes = reserved_palette_writes + 1
      end
    end
    if not sample or sample.written or address:read(0) ~= FLOOR_X then return end
    if ((cpu.state.SR.value >> 8) & 7) ~= 2 then return end
    if (pc >= IRQ_ACK and pc < 0x10eb40) or (pc >= 0x2f8800 and pc < 0x2fa000)
        or (sample.step == 2 and pc == PAIRED_FLOOR_WRITE) then
      sample.written = true
      max_write_cycles = math.max(max_write_cycles, cpu_cycles(h.m.time:as_double() - sample.time))
      if not sample.expected then outside_table_writes = outside_table_writes + 1 end
      if not pending and (sample.sr & 0x0700) == 0 then pending = sample end
    end
  end)
  taps[4] = mem:install_read_tap(0x3c0000, 0x3c0003, 'detail_read', function()
    resume_access('read', cpu.state.CURPC.value)
  end)

  taps[5] = mem:install_write_tap(0x3c000a, 0x3c000b, 'raster_reload', function(_, data, mask)
    if mask == 0xffff and cpu.state.CURPC.value == RELOAD_PC and active() then
      reloads[data] = true
    end
  end)

  run.reset_notifier = emu.add_machine_reset_notifier(function()
    run.reset = true
  end)
  run.stop_notifier = emu.add_machine_stop_notifier(function()
    local bad_count, measured_count = 0, 0
    for _ in pairs(bad_frames) do bad_count = bad_count + 1 end
    for _ in pairs(measured_frames) do measured_count = measured_count + 1 end
    if sample and sample.expected then unmeasured_samples = unmeasured_samples + 1 end
    local keys = {}
    for key in pairs(counts) do keys[#keys + 1] = key end
    table.sort(keys)
    for _, key in ipairs(keys) do summary:write(key, '\t', table.concat(counts[key], '\t'), '\n') end
    summary:close()
    errors:close()
    resumes:close()
    print(string.format('RASTER samples=%d skipped=%d error_gt2=%d max_px=%d bad_frames_gt8=%d a6_ne_108000=%d outside_table=%d outside_table_writes=%d',
      samples, skipped, errors_gt2, max_error, bad_count, bad_a6, outside_table, outside_table_writes))
    print(string.format('RASTER_VRAM next_address=%d next_data=%d bad_resumes=%d', address_writes, data_accesses, bad_resumes))
    local periods = {}
    for value in pairs(reloads) do periods[#periods + 1] = string.format('%04x', value) end
    table.sort(periods)
    print(string.format('RASTER_TIMING timer_reload=%s max_ack_to_write=%d',
      table.concat(periods, ','), max_write_cycles))
    print(string.format('RASTER_COVERAGE measured_frames=%d unmeasured_samples=%d',
      measured_count, unmeasured_samples))
    if paired_rows > 0 then print('RASTER_PAIRED rows=' .. paired_rows) end
    local complete = samples > 0 and address_writes + data_accesses > 0
    if packed_palettes then print('RASTER_PALETTE reserved_attr_writes=' .. reserved_palette_writes) end
    local pass = complete and not run.reset and bad_a6 == 0 and bad_resumes == 0 and reserved_palette_writes == 0
    local reset = run.reset and 1 or 0
    print(string.format('RASTER_RESULT %s stage=%02x reset=%d', pass and 'PASS' or 'FAIL', stage, reset))
    if decor then
      -- Match bgcheck's minimum active-frame coverage with actual floor
      -- measurements. One surviving clean sample must not qualify a replay.
      local floor_ok = pass and measured_count >= 900 and bad_count == 0 and outside_table_writes == 0
      print(string.format('RASTER_FLOOR_RESULT %s stage=%02x samples=%d max_px=%d bad_frames_gt8=%d outside_table_writes=%d measured_frames=%d',
        floor_ok and 'PASS' or 'FAIL', stage, samples, max_error, bad_count, outside_table_writes, measured_count))
    end
  end)
  if not combat then dofile(assert(os.getenv('WHPR_FINE_SCRIPT')))(h) end
end

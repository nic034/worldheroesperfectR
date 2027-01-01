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
  -- Optional independent context audit; no writes to the emulated machine.
  local audit_enabled = os.getenv('WHPR_RASTER_CONTEXT') == '1'
  local transfer_enabled = os.getenv('WHPR_SPRITE_TRANSFER_TRACE') == '1'
  assert(not transfer_enabled or audit_enabled, 'sprite transfer trace requires context audit')
  local mod_item
  if audit_enabled then
    for name, item in pairs(spritegen.items) do
      if name:match('/m_vram_modulo$') then mod_item = emu.item(item) end
    end
    assert(mod_item, 'VRAM modulo state unavailable for context audit')
  end
  local decor = os.getenv('WHPR_DECOR_RASTER_DIR')
  local dir = decor or assert(os.getenv('OUT'))
  local first = decor and assert(tonumber(os.getenv('T'))) or 2201
  local last = decor and first + 1020 or math.huge
  local summary = assert(io.open(dir .. '/raster.tsv', 'w'))
  local errors = assert(io.open(dir .. '/floor_errors.tsv', 'w'))
  local resumes = assert(io.open(dir .. '/vram_resume_errors.tsv', 'w'))
  local gap_trace
  if os.getenv('WHPR_RASTER_GAP_TRACE') == '1' then
    gap_trace = assert(io.open(dir .. '/raster-groups.tsv', 'w'))
    gap_trace:write('frame\tline\tstep\tpc\tsr\treason\tnext_frame\tnext_line\twritten\n')
  end
  local clear_file
  if os.getenv('WHPR_CLEAR_TAIL_IRQ_TRACE') == '1' then
    assert(audit_enabled and gap_trace, 'clear-tail trace requires context and gap audit')
    clear_file = assert(io.open(dir .. '/scb3-clear-irq.tsv', 'w'))
    clear_file:write('frame\tline\tpc\tsr\treason\twritten\td3\tbefore\tmodulo\trestore_count\trestore_address\trestore_cycles\n')
  end
  local function record_group(group, reason, next_frame, next_line)
    if gap_trace then
      gap_trace:write(string.format('%d\t%d\t%d\t%06x\t%04x\t%s\t%d\t%d\t%d\n',
        group.frame,group.scanline,group.step,group.pc,group.sr,reason,
        next_frame,next_line,group.written and 1 or 0))
    end
    if clear_file and group.clear then
      local x = group.clear
      clear_file:write(string.format('%d\t%d\t%06x\t%04x\t%s\t%d\t%d\t%d\t%d\t%d\t%d\t%d\n',
        group.frame,group.scanline,group.pc,group.sr,reason,group.written and 1 or 0,
        x.d3,x.before,x.modulo,x.count,x.restored,x.cycles))
    end
  end

  summary:write('pc\tsr\tsamples\tskipped\tbad_gt2\tmax_px\n')
  errors:write('frame\tline\tpc\tsr\tactual_x\texpected_x\terror_px\twritten\tusp\n')
  resumes:write('frame\tline\tinterrupted_pc\taccess_pc\taccess\texpected_address\tactual_address\n')

  local audit, audit_target, mod_pending
  local audit_contexts, audit_observed, audit_unresolved, audit_mod_errors = 0, 0, 0, 0
  local audit_mod_checks, audit_mod_replaced, audit_mod_unresolved = 0, 0, 0
  local audit_mod_started, audit_mod_terminal, audit_mod_partial = 0, 0, 0
  if audit_enabled then
    audit = assert(io.open(dir .. '/raster_context.tsv', 'w'))
    audit:write('frame\tline\tinterrupted_pc\taddress\tmodulo\taccess_pc\tkind\taccess_address\taccess_modulo\n')
  end
  local transfer
  local transfer_count = 0
  if transfer_enabled then
    transfer = assert(io.open(dir .. '/sprite_transfer.tsv', 'w'))
    transfer:write('frame\tline\tpc\taddress\tmodulo\td0\td1\td2\td3\td4\td5\td6\td7\ta0\ta1\ta2\ta3\ta4\ta5\tobject_col\tstack_long_after_exception\n')
  end
  local taps, counts, bad_frames, measured_frames = {}, {}, {}, {}
  run.taps = taps
  local sample, pending
  local samples, skipped, errors_gt2, max_error, bad_a6 = 0, 0, 0, 0, 0
  local outside_table, outside_table_writes = 0, 0
  local address_writes, data_accesses, bad_resumes = 0, 0, 0
  local reloads, max_write_cycles = {}, 0
  local max_write_pc, max_write_frame, max_write_line = 0,0,0
  local unmeasured_samples, paired_rows = 0, 0
  local redundancy_enabled = os.getenv('WHPR_RASTER_REDUNDANCY') == '1'
  local comparable_groups, unchanged_groups, unchanged_written_groups = 0,0,0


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

  local function finish_line(line, step)
    local written = line.written and step == 0
    local actual = vram:read(FLOOR_X) >> 7
    local expected = line.expected_rows[step+1] >> 7
    local delta = math.abs(actual - expected)
    delta = math.min(delta, 512 - delta)
    local key = string.format('%06x\t%04x', line.pc, line.sr)
    local bin = counts[key] or {0, 0, 0, 0}
    counts[key] = bin
    samples = samples + 1
    measured_frames[line.frame] = true
    bin[1] = bin[1] + 1
    if step > 0 then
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
    if not pending and not audit_target and not mod_pending then return end
    local level = (cpu.state.SR.value >> 8) & 7
    -- The low-ROM main loop may explicitly mask IRQs to level 7.
    if level ~= 0 and (level ~= 7 or pc >= 0x100000) then return end
    if audit_target then
      audit:write(string.format('%d\t%d\t%06x\t%04x\t%04x\t%06x\t%s\t%04x\t%04x\n',
        audit_target.frame, audit_target.scanline, audit_target.pc, audit_target.address,
        audit_target.modulo, pc, kind, address:read(0), mod_item:read(0) & 0xffff))
      audit_observed = audit_observed + 1
      audit_target = nil
    end
    if mod_pending then
      if kind == 'modulo' then
        audit_mod_replaced = audit_mod_replaced + 1
        mod_pending = nil -- main code explicitly establishes a new increment
      elseif kind == 'write' then
        audit_mod_checks = audit_mod_checks + 1
        if (mod_item:read(0) & 0xffff) ~= mod_pending.modulo then
          audit_mod_errors = audit_mod_errors + 1
          print(string.format('RASTER_MOD_MISMATCH frame=%d line=%d pc=%06x next=%06x expected=%04x actual=%04x',
            mod_pending.frame, mod_pending.scanline, mod_pending.pc, pc,
            mod_pending.modulo, mod_item:read(0) & 0xffff))
        end
        mod_pending = nil
      end
    end
    if not pending or kind == 'modulo' then return end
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
        record_group(sample, 'paired', frame, scanline)
        for row = 0,sample.step-1 do finish_line(sample, row) end
        if redundancy_enabled then
          comparable_groups = comparable_groups + 1
          if sample.already_equal then
            unchanged_groups = unchanged_groups + 1
            if sample.written then unchanged_written_groups = unchanged_written_groups + 1 end
          end
        end

      else
        -- No next-line observation: this coordinate was not measured. Keep
        -- the gap visible instead of counting it as a correct floor position.
        unmeasured_samples = unmeasured_samples + 1
        local reason = frame ~= sample.frame and 'frame_boundary' or
          (scanline > sample.scanline + sample.step and 'late' or 'early_or_same')
        record_group(sample, reason, frame, scanline)
      end
    end
    sample = nil
    if not active() or scanline < 24 or scanline >= 239 then return end
    local usp = cpu.state.USP.value
    local reload = mem:read_u16(0x108532)
    local step = reload == PAIRED_RELOAD and 2 or reload == 0x0482 and 3 or reload == 0x0603 and 4 or 1
    local source = usp + (step-1)*2
    local in_table = usp >= TABLE_START and source < TABLE_END and (usp & 1) == 0
    if not in_table then outside_table = outside_table + 1 end
    local expected_rows = {}
    if in_table then
      for row = 0,step-1 do expected_rows[row+1] = mem:read_u16(usp+row*2) end
    end
    local sp = cpu.state.SP.value
    if cpu.state.A6.value ~= 0x108000 then bad_a6 = bad_a6 + 1 end
    sample = {
      frame = frame, time = now, scanline = scanline, usp = usp, pc = mem:read_u32(sp + 2),
      sr = mem:read_u16(sp), expected = in_table and mem:read_u16(usp) or nil, address = address:read(0),
      step = step, expected_rows = expected_rows,
    }
    if clear_file and in_table and sample.pc >= 0xbbfc and sample.pc < 0xbc10 then
      sample.clear = {d3=cpu.state.D3.value & 0xffff,before=sample.address,
        modulo=mod_item:read(0)&0xffff,count=0,restored=-1,cycles=-1}
    end
    if redundancy_enabled and in_table then
      local old = vram:read(FLOOR_X)
      sample.already_equal = true
      for _, wanted in ipairs(expected_rows) do
        if wanted ~= old then sample.already_equal = false end
      end
    end
    if audit_enabled and (sample.sr & 0x0700) == 0 then
      sample.modulo = mod_item:read(0) & 0xffff
      if transfer and ((sample.pc >= 0xbc12 and sample.pc < 0xbf2a)
                        or (sample.pc >= 0xcb00 and sample.pc <= 0xcce4)) then
        local v = {tostring(frame),tostring(scanline),string.format('%06x',sample.pc),
                   string.format('%04x',sample.address),string.format('%04x',sample.modulo)}
        for i=0,7 do v[#v+1]=string.format('%08x',cpu.state['D'..i].value & 0xffffffff) end
        for i=0,5 do v[#v+1]=string.format('%08x',cpu.state['A'..i].value & 0xffffffff) end
        local obj=cpu.state.A0.value & 0xffffff
        local col=(obj >= 0x100000 and obj <= 0x10ffe0 and obj%2==0) and mem:read_u16(obj+0x1c) or 0xffff
        v[#v+1]=string.format('%04x',col)
        v[#v+1]=string.format('%08x',mem:read_u32(sp+6))
        transfer:write(table.concat(v,'\t'),'\n')
        transfer_count=transfer_count+1
      end
      if audit_target then audit_unresolved = audit_unresolved + 1 end
      audit_contexts = audit_contexts + 1
      audit_target = sample
    end
  end)
  taps[2] = mem:install_write_tap(0x3c0000, 0x3c0001, 'detail_address', function(_,data,mask)
    local pc = cpu.state.CURPC.value
    if sample and sample.clear and (pc == 0x2f9e8a or pc == 0x2f9e86)
        and ((cpu.state.SR.value >> 8) & 7) == 2 then
      local x = sample.clear
      assert(mask==0xffff,'partial SCB3 restore')
      x.count = x.count+1
      x.restored = data&0xffff
      x.cycles = cpu_cycles(h.m.time:as_double()-sample.time)
    end
    resume_access('address', pc)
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
        or (sample.step >= 2 and pc == PAIRED_FLOOR_WRITE) then
      sample.written = true
      local elapsed = cpu_cycles(h.m.time:as_double() - sample.time)
      if elapsed > max_write_cycles then
        max_write_cycles, max_write_pc, max_write_frame, max_write_line =
          elapsed, sample.pc, sample.frame, sample.scanline
      end
      if not sample.expected then outside_table_writes = outside_table_writes + 1 end
      if not pending and (sample.sr & 0x0700) == 0 then pending = sample end
      if audit_enabled and not mod_pending and sample.modulo ~= nil then
        mod_pending = sample
        audit_mod_started = audit_mod_started + 1
      end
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

  if audit_enabled then
    taps[6] = mem:install_write_tap(0x3c0004, 0x3c0005, 'detail_modulo', function(_, _, mask)
      -- Only a full word proves the main code has established the increment.
      local level = (cpu.state.SR.value >> 8) & 7
      if level == 2 and sample and sample.modulo ~= nil and not mod_pending then
        mod_pending = sample
        audit_mod_started = audit_mod_started + 1
      elseif mask == 0xffff then
        resume_access('modulo', cpu.state.CURPC.value)
      elseif mod_pending and (level == 0 or (level == 7 and cpu.state.CURPC.value < 0x100000)) then
        audit_mod_partial = audit_mod_partial + 1
      end
    end)
  end

  -- Read-only audit of the floor-table producer; enabled only during
  -- targeted optimisation qualification. Independent of IRQ floor samples.
  if os.getenv('WHPR_FLOOR_LOOP_AUDIT') == '1' then
    local loops, rows, plain, wave, user, changed, errors, incomplete = 0,0,0,0,0,0,0,0
    local building, index, cached_flag = false,0,0
    local flag_address = 0x10850c
    local producer_start = 0x108540
    local function signed8(x) return x < 128 and x or x-256 end
    local function signed16(x) return x < 32768 and x or x-65536 end
    local function producer()
      local pc = cpu.state.CURPC.value
      return pc >= 0x2fa88c and pc < 0x2fa8fe
    end
    taps[7] = mem:install_write_tap(flag_address,flag_address+1,'floor_wave_flag',function(_,data,mask)
      if building and (mask & 0xff00) ~= 0 and ((data >> 8) & 255) ~= cached_flag then
        changed = changed + 1
      end
    end)
    taps[8] = mem:install_write_tap(producer_start,producer_start+159,'floor_producer',function(addr,data,mask)
      if not producer() then return end
      if addr == producer_start then
        if building then incomplete = incomplete + 1 end
        building,index,cached_flag = true,0,mem:read_u8(flag_address)
        loops = loops + 1
        if (cpu.state.SR.value & 0x2000) == 0 then user = user + 1 end
      end
      if not building or addr ~= producer_start+2*index or mask ~= 0xffff then
        errors = errors+1; return
      end
      local expected = cpu.state.D6.value & 0xffff
      if index > 0 then
        expected = expected - (cpu.state.D0.value & 0xff80)
        if cached_flag ~= 0 then
          wave = wave + 1
          local i = mem:read_u16(0x108514)
          local j = mem:read_u16(0x10851c)
          local k = mem:read_u16(0x10851e)
          local x = signed8(mem:read_u8(cpu.state.A1.value + signed16((i-1)&0xffff)))
          local y = signed8(mem:read_u8(cpu.state.A2.value + ((j-1+k)&63)))
          expected = expected + math.floor((math.floor(x/2)+math.floor(y/2))*128*signed16(i)/64)
        else plain = plain + 1 end
      end
      if (expected & 0xffff) ~= (data & 0xffff) then errors = errors+1 end
      index,rows = index+1,rows+1
      if index == 80 then building = false end
    end)
    run.floor_loop_notifier = emu.add_machine_stop_notifier(function()
      print(string.format('FLOOR_LOOP loops=%d rows=%d plain=%d wave=%d user=%d flag_changes=%d errors=%d incomplete=%d',
        loops,rows,plain,wave,user,changed,errors,incomplete+(building and 1 or 0)))
    end)
  end

  run.reset_notifier = emu.add_machine_reset_notifier(function()
    run.reset = true
  end)
  run.stop_notifier = emu.add_machine_stop_notifier(function()
    local bad_count, measured_count = 0, 0
    for _ in pairs(bad_frames) do bad_count = bad_count + 1 end
    for _ in pairs(measured_frames) do measured_count = measured_count + 1 end
    if sample and sample.expected then
      unmeasured_samples = unmeasured_samples + 1
      record_group(sample, 'stop', -1, -1)
    end
    if gap_trace then assert(gap_trace:close()) end
    if clear_file then assert(clear_file:close()) end
    local keys = {}
    for key in pairs(counts) do keys[#keys + 1] = key end
    table.sort(keys)
    for _, key in ipairs(keys) do summary:write(key, '\t', table.concat(counts[key], '\t'), '\n') end
    if audit then
      if audit_target then audit_unresolved = audit_unresolved + 1 end
      if mod_pending then
        -- A replay can stop between IRQ return and the next main-loop write.
        -- Audit the actual final register rather than fabricate an access.
        if (mod_item:read(0) & 0xffff) == mod_pending.modulo then
          audit_mod_terminal = 1
        else
          audit_mod_unresolved = 1
        end
      end
      audit:close()
      print(string.format('RASTER_CONTEXT contexts=%d observed=%d unresolved=%d mod_checks=%d mod_replaced=%d mod_unresolved=%d mod_errors=%d mod_started=%d mod_terminal=%d mod_partial=%d',
        audit_contexts, audit_observed, audit_unresolved, audit_mod_checks, audit_mod_replaced,
        audit_mod_unresolved, audit_mod_errors, audit_mod_started, audit_mod_terminal, audit_mod_partial))
    end
    if transfer then
      transfer:close()
      print('SPRITE_TRANSFER samples='..transfer_count)
    end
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
    print(string.format('RASTER_PEAK pc=%06x frame=%d line=%d', max_write_pc, max_write_frame, max_write_line))
    print(string.format('RASTER_COVERAGE measured_frames=%d unmeasured_samples=%d',
      measured_count, unmeasured_samples))
    if paired_rows > 0 then print('RASTER_PAIRED rows=' .. paired_rows) end
    if redundancy_enabled then
      print(string.format('RASTER_REDUNDANCY comparable=%d unchanged=%d unchanged_written=%d',
        comparable_groups,unchanged_groups,unchanged_written_groups))
    end

    local complete = samples > 0 and address_writes + data_accesses > 0
    if packed_palettes then print('RASTER_PALETTE reserved_attr_writes=' .. reserved_palette_writes) end
    local pass = complete and not run.reset and bad_a6 == 0 and bad_resumes == 0 and reserved_palette_writes == 0 and audit_mod_errors == 0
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

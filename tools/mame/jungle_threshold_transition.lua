return function(h)
  local script = debug.getinfo(1, 'S').source:sub(2)
  local directory = assert(script:match('^(.*[/\\])'))
  dofile(directory .. 'round_clock_continue.lua')(h)
  local mem,cpu=h.mem,h.cpu
  if os.getenv('WHPR_FORCE_ROUTE') == '1' then
    -- Existing B2_STAGE diagnostic selector latch, not a direct stage write.
    local previous=h.on_continue_phase
    local desired
    local function force_stage(stage)
      mem:write_u8(0x105f7f,stage)
      mem:write_u8(0x105f7e,0xa5)
    end
    h.on_continue_phase=function(phase)
      if previous then previous(phase) end
      if phase=='mode_first' then desired=0x18; force_stage(desired)
      elseif phase=='mode_return' then desired=0x17; force_stage(desired)
      elseif phase=='fight_first' or phase=='fight_return' then desired=nil; mem:write_u8(0x105f7e,0) end
    end
    emu.register_frame_done(function()
      if desired and h.frame()%50==0 then force_stage(desired) end
    end)
  end
  local expect=tonumber(assert(os.getenv('WHPR_EXPECT_THRESHOLD')),16)
  local seen,failures={},0
  local threshold=0x10eb1c
  local event_count=0
  local log=assert(io.open(assert(os.getenv('WHPR_THRESHOLD_LOG')),'w'))
  log:write('frame\tevent\tpc\tstage\tphase\tbank\trasok\tvalue\tdata\n')
  local function event(tag,data)
    event_count=event_count+1
    log:write(('%d\t%s\t%06x\t%02x\t%02x\t%02x\t%02x\t%04x\t%04x\n'):format(h.frame(),tag,cpu.state.CURPC.value,
      mem:read_u8(0x10b005),mem:read_u8(0x10b004),mem:read_u8(0x105f02),mem:read_u8(0x105f0d),
      mem:read_u16(threshold),data or 0))
  end
  local taps={}
  taps[1]=mem:install_write_tap(threshold,threshold+1,'threshold_transition',function(_,data,mask)
    if mask==0xffff then event('threshold_write',data) end
  end)
  taps[2]=mem:install_write_tap(0x2ffff0,0x2ffff1,'bank_transition',function(_,data,mask)
    if mask==0xffff then event('bank_write',data) end
  end)
  taps[3]=mem:install_write_tap(0x105f0c,0x105f0d,'rasok_transition',function(_,data,mask)
    if (mask & 0x00ff) ~= 0 then event('rasok_write',data) end
  end)
  taps[5]=mem:install_write_tap(0x105f02,0x105f03,'dmact_transition',function(_,data,mask)
    if (mask & 0xff00) ~= 0 then event('dmact_write',data) end
  end)
  taps[4]=mem:install_write_tap(0x3c000c,0x3c000d,'threshold_at_irq',function(_,data,mask)
    local pc=cpu.state.CURPC.value
    if (data & mask & 2)==0 or (pc~=0x10ea80 and pc~=0x2f92b8) then return end
    local stage,bank,rasok,phase=mem:read_u8(0x10b005),mem:read_u8(0x105f02),mem:read_u8(0x105f0d),mem:read_u8(0x10b004)
    if rasok==0 or phase~=2 or bank<2 or bank>6 or stage<0x15 or stage>0x1c then return end
    local bucket=seen[stage] or {irq=0,vbl=0,threshold=mem:read_u16(threshold),bad=0}
    seen[stage]=bucket
    if pc==0x10ea80 then bucket.irq=bucket.irq+1 else bucket.vbl=bucket.vbl+1 end
    local v=mem:read_u16(threshold)
    local expected=stage==0x18 and expect or 0xeac6
    if v~=expected or mem:read_u16(0x10eb18)~=0x0c80 then
      failures=failures+1; bucket.bad=bucket.bad+1
      if bucket.bad<=20 then event('bad_active_irq',expected) end
    end
  end)
  h.whpr_threshold_taps=taps
  h.whpr_threshold_stop=emu.add_machine_stop_notifier(function()
    for stage,x in pairs(seen) do
      print(('THRESHOLD stage=%02x irq=%d vbl=%d initial=%04x invalid=%d'):format(stage,x.irq,x.vbl,x.threshold,x.bad))
    end
    local good=failures==0 and seen[0x18] and seen[0x17] and seen[0x18].irq>0 and seen[0x17].irq>0
    print(('THRESHOLD_RESULT %s failures=%d transitions=%d'):format(good and 'PASS' or 'FAIL',failures,event_count))
    log:close()
  end)
end

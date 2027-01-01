-- Read-only MAME debugger timestamps for native foreground and IRQ spans.
-- Stops only in the debugger; no emulated register or memory is modified.
-- A span is vector-entry to immediately before RTE, not exception overhead.
return function(h, output)
  local dbg = assert(h.m.debugger, 'CPU-cost trace requires -debug -debugger none')
  local cpu, mem = h.cpu, h.mem
  local f = assert(io.open(output .. '/cpu-cost.csv','w'))
  f:write('segment,frame,kind,cycle,pc,sp,sr,aux\n')
  local points = {
    {0xbb5e,'sprite_enter'}, {0xbc10,'sprite_return'}, {0xbc16,'sprite_return'},
    {0xbbc2,'object_enter'}, {0xbbce,'object_return'}, {0xbc12,'object_abort'},
    {0xe7b2,'update'}, {0xe9a2,'d410_enter'}, {0xe9a8,'d410_return'},
    {0xe9aa,'bios_enter'}, {0xe9b0,'bios_return'},
    {0xe9c6,'hud_enter'}, {0xe9cc,'hud_return'},
    {0xe9d4,'hud2_enter'}, {0xe9da,'hud2_return'},
    {0xeac6,'wait_enter'}, {0xead0,'wait_return'},
    {0x9018,'irq1_enter'}, {0x929e,'irq1_return'},
    {0x901e,'irq2_enter'}, {0x10eac6,'irq2_return'}, {0x04da0e,'irq2_return'},
    {0x2f9dc6,'irq2_return'}, {0x2f9e94,'irq2_return'}, {0x2f9fda,'irq2_return'},
    {0x92e4,'irq3_enter'}, {0x92ec,'irq3_return'},
  }
  local active = false
  local prev_marker, prev_cycle, prev_scan = nil,nil,nil
  local counts = {address=0,data=0,modulo=0,reads=0}
  local seen_frames, records = 0,0
  local function bus(kind)
    if not active then return end
    local pc=cpu.state.CURPC.value
    if pc>=0xbb5e and pc<=0xc47a or pc>=0xcb1e and pc<=0xce80 then
      counts[kind]=counts[kind]+1
    end
  end
  local taps={
    mem:install_write_tap(0x3c0000,0x3c0001,'cpu-cost-address',function()bus('address')end),
    mem:install_write_tap(0x3c0002,0x3c0003,'cpu-cost-data',function()bus('data')end),
    mem:install_write_tap(0x3c0004,0x3c0005,'cpu-cost-modulo',function()bus('modulo')end),
    mem:install_read_tap(0x3c0000,0x3c0003,'cpu-cost-read',function()bus('reads')end),
  }
  local function command(s)
    dbg:command(s)
  end
  local function arm()
    dbg.visible_cpu=cpu
    command('do temp0=0')
    for _,p in ipairs(points) do
      command(string.format('bpset %X,1,{printf "WHPR_CPU %s %%X %%X %%X %%X",totalcycles,pc,sp,sr;g}',p[1],p[2]))
      assert(dbg.consolelog[#dbg.consolelog]:match('^Breakpoint .* set$'), 'CPU-cost point install failed')
    end
    -- Count list probes without ever stopping/logging per scanned descriptor.
    command('bpset BBA2,(temp0=temp0+1)==0,{g}')
    assert(dbg.consolelog[#dbg.consolelog]:match('^Breakpoint .* set$'), 'CPU-cost scan counter install failed')
    active=true
  end
  local function marker(frame)
    command(string.format('printf "WHPR_CPU_BOUNDARY %d %%X %%X",totalcycles,temp0',frame))
    local last=dbg.consolelog[#dbg.consolelog]
    local fm,cycle,scan=last:match('^WHPR_CPU_BOUNDARY (%d+) (%x+) (%x+)$')
    assert(tonumber(fm)==frame,'CPU-cost boundary command failed: '..tostring(last))
    return last,tonumber(cycle,16),tonumber(scan,16)
  end
  local function flush(segment, frame, start)
    if not active then
      if segment then
        arm()
        prev_marker,prev_cycle,prev_scan=marker(frame)
      end
      return
    end
    local current,cycle,scan=marker(frame)
    if not start then
      counts={address=0,data=0,modulo=0,reads=0}
      prev_marker,prev_cycle,prev_scan=current,cycle,scan
      return
    end
    local log=dbg.consolelog
    local idx=#log-1
    -- Some debugger builds evict old console records; locate the exact
    -- preceding boundary or fail, rather than silently dropping events.
    while idx>0 and log[idx]~=prev_marker do idx=idx-1 end
    assert(idx>0,'CPU-cost debugger log lost previous boundary')
    if start then
      assert(cycle>prev_cycle and scan>=prev_scan,'nonmonotonic CPU cycle or scan count')
      f:write(string.format('%d,%d,begin,%d,0,0,0,%d\n',segment,frame,prev_cycle,scan-prev_scan))
      for i=idx+1,#log-1 do
        local kind,t,pc,sp,sr=log[i]:match('^WHPR_CPU (%w[%w_]+) (%x+) (%x+) (%x+) (%x+)$')
        if kind then
          f:write(string.format('%d,%d,%s,%d,%s,%s,%s,0\n',segment,frame,kind,tonumber(t,16),pc:lower(),sp:lower(),sr:lower()))
          records=records+1
        elseif log[i]:match('^WHPR_CPU ') then error('malformed CPU-cost log') end
      end
      f:write(string.format('%d,%d,end,%d,0,0,0,%d:%d:%d:%d\n',segment,frame,cycle,counts.address,counts.data,counts.modulo,counts.reads))
      seen_frames=seen_frames+1
    end
    counts={address=0,data=0,modulo=0,reads=0}
    prev_marker,prev_cycle,prev_scan=current,cycle,scan
  end
  local stop=emu.add_machine_stop_notifier(function()
    assert(f:close())
    print(string.format('CPU_COST frames=%d events=%d',seen_frames,records))
  end)
  return {flush=flush,taps=taps,stop=stop}
end

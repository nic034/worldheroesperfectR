-- Native VBlank-counter observations; optional intervention is diagnostic only. Capture the counter at
-- service entry and at the initial wait read, plus actual counter writes.
-- The repeated poll at EACA is deliberately not logged.
return function(h, output)
  local cpu,mem=h.cpu,h.mem
  local f=assert(io.open(output..'/wait-counter.csv','w'))
  f:write('segment,frame,cycle,event,pc,counter,mask\n')
  local active=false
  local policy=os.getenv('WHPR_VBLANK_CREDIT_POLICY') or 'all'
  local probe=os.getenv('WHPR_VBLANK_CREDIT_PROBE')=='1'
  local snapshot_input1,snapshot_input2
  local snapshot,credits=nil,0
  local fallback_pc=tonumber(os.getenv('WHPR_NATIVE_WAIT_FALLBACK_PC') or '',16)
  local eligible_pc=tonumber(os.getenv('WHPR_NATIVE_WAIT_ELIGIBLE_PC') or '',16)
  local eligible_read=nil
  local native_file,native_events,native_fallback,native_sp=nil,{},nil,nil
  local beam_file,beam_events,beam_at_entry=nil,{},nil
  if os.getenv('WHPR_NATIVE_WAIT_BEAM_TRACE')=='1' then
    assert(fallback_pc,'beam audit requires native wait observer')
    beam_file=assert(io.open(output..'/wait-beam.csv','w'))
    beam_file:write('segment,frame,cycle,entry_frame,entry_beam,poll_beam\n')
  end
  if fallback_pc then
    assert(not probe,'native wait observer cannot intervene')
    native_file=assert(io.open(output..'/wait-native.csv','w'))
    native_file:write('segment,frame,cycle,snapshot,actual,poll,sp_entry,sp_poll,fallback,bios_mode,input1,input2,hitstop1,hitstop2'..(eligible_pc and ',eligible_read' or '')..'\n')
  end
  local credit_events={}
  local credit_file
  if probe then
    credit_file=assert(io.open(output..'/wait-credit.csv','w'))
    credit_file:write('segment,frame,cycle,snapshot,actual,bios_mode,input1,input2,hitstop1,hitstop2\n')
    print('VBLANK_CREDIT_PROBE diagnostic_only=1')
  end
  local events={}
  local function event(kind,pc,value,mask)
    events[#events+1]={h.m.time:as_double(),kind,pc,value&0xffff,mask&0xffff}
  end
  local taps={
    mem:install_read_tap(0x108206,0x108207,'whpr-wait-snapshot',function(_,data,mask)
      local pc=cpu.state.CURPC.value
      if active and fallback_pc and snapshot and pc==fallback_pc then native_fallback=data&0xffff end
      if active and eligible_pc and snapshot and pc==eligible_pc then eligible_read=data&0xffff end
      if active and fallback_pc and snapshot and pc==0xeaca then
        local sp=(cpu.state.A7 or cpu.state.SP).value
        local poll=cpu.state.D0.value&0xffff
        event('wait',0xeaca,data,mask)
        if eligible_read and poll==eligible_read then native_fallback=eligible_read end
        native_events[#native_events+1]={h.m.time:as_double(),snapshot,data&0xffff,poll,native_sp,sp,native_fallback or -1,
          mem:read_u8(0x10fd82),mem:read_u8(0x106000),mem:read_u8(0x106100),mem:read_u8(0x106045)&127,mem:read_u8(0x106145)&127,eligible_read or -1}
        if beam_file then
          assert(beam_at_entry,'missing entry beam')
          beam_events[#beam_events+1]={h.m.time:as_double(),beam_at_entry[1],beam_at_entry[2],mem:read_u16(0x3c0006)}
          beam_at_entry=nil
        end
        snapshot=nil;native_fallback=nil;eligible_read=nil
      end
      if active and not fallback_pc and pc==0xeac6 then
        event('wait',0xeac6,data,mask)
        local old=snapshot;snapshot=nil
        local i1,i2,hs1,hs2=mem:read_u8(0x106000),mem:read_u8(0x106100),mem:read_u8(0x106045)&127,mem:read_u8(0x106145)&127
        local policy_ok=policy=='all' or (hs1==0 and hs2==0 and i1==snapshot_input1 and i2==snapshot_input2
          and (policy=='stable' or (policy=='neutral' and i1==0 and i2==0)))
        -- Replace only this one read, never the counter itself. Native CMP
        -- at EACA still sees the current hardware-driven value.
        if probe and policy_ok and old and mask==0xffff and ((data-old)&0xffff)==1
          and not h.aes and mem:read_u8(0x10b005)==0x16
          and mem:read_u8(0x10b004)==2 and mem:read_u8(0x10c120)==0
          and mem:read_u8(0x10b408)==3 and mem:read_u8(0x10c1da)<3 then
          credits=credits+1
          credit_events[#credit_events+1]={h.m.time:as_double(),old,data&0xffff,mem:read_u8(0x10fd82),i1,i2,hs1,hs2}
          return old
        end
      end
    end),
    mem:install_write_tap(0x108206,0x108207,'whpr-wait-counter',function(_,data,mask)
      if active then event('counter_write',cpu.state.CURPC.value,data,mask) end
    end),
  }
  local function update()
    if active and beam_file then beam_at_entry={h.frame(),mem:read_u16(0x3c0006)} end
    if active then snapshot=mem:read_u16(0x108206);native_sp=(cpu.state.A7 or cpu.state.SP).value;native_fallback=nil;eligible_read=nil;snapshot_input1=mem:read_u8(0x106000);snapshot_input2=mem:read_u8(0x106100);event('update',0xe7b2,snapshot,0xffff) end
  end
  local function flush(segment,frame,start)
    if start then
      for _,e in ipairs(events) do
        f:write(string.format('%d,%d,%d,%s,%x,%04x,%04x\n',segment,frame,
          math.floor((e[1]-start)*12000000+0.5),e[2],e[3],e[4],e[5]))
      end
    end
    if start and probe then
      for _,e in ipairs(credit_events) do
        credit_file:write(string.format('%d,%d,%d,%04x,%04x,%02x,%02x,%02x,%d,%d\n',segment,frame,
          math.floor((e[1]-start)*12000000+0.5),e[2],e[3],e[4],e[5],e[6],e[7],e[8]))
      end
    end
    if start and native_file then
      for _,e in ipairs(native_events) do
        native_file:write(string.format('%d,%d,%d,%04x,%04x,%04x,%06x,%06x,%d,%02x,%02x,%02x,%d,%d',
          segment,frame,math.floor((e[1]-start)*12000000+0.5),e[2],e[3],e[4],e[5],e[6],e[7],e[8],e[9],e[10],e[11],e[12])..(eligible_pc and string.format(',%d',e[13]) or '')..'\n')
      end
    end
    if start and beam_file then
      for _,e in ipairs(beam_events) do
        beam_file:write(string.format('%d,%d,%d,%d,%04x,%04x\n',segment,frame,
          math.floor((e[1]-start)*12000000+0.5),e[2],e[3],e[4]))
      end
    end
    beam_events={}
    events={};credit_events={};native_events={};active=segment~=nil
    if not active then snapshot=nil end
  end
  local stop=emu.add_machine_stop_notifier(function()
    assert(f:close());if native_file then assert(native_file:close()) end
    if beam_file then assert(beam_file:close()) end
    if probe then assert(credit_file:close());print(string.format('VBLANK_CREDIT_SUMMARY count=%d',credits)) end
  end)
  return {update=update,flush=flush,taps=taps,stop=stop}
end

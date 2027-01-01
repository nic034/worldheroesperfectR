-- Native bus observer, no debugger and no emulated writes. Bus span is elapsed
-- time from first to last observed access in a frame, NOT exclusive CPU time.
return function(h, output)
  local cpu,mem=h.cpu,h.mem
  local sg=h.m.devices[':spritegen']
  local address=emu.item(sg.items['0/m_vram_offset'])
  local modulo
  for name,item in pairs(sg.items) do
    if name:match('/m_vram_modulo$') then modulo=emu.item(item) end
  end
  assert(modulo,'VRAM modulo unavailable')
  local setup=assert(io.open(output..'/sprite-bus-setup.csv','w'))
  setup:write('segment,frame,pc,kind,count,same,partial\n')
  local csv=assert(io.open(output..'/sprite-bus.csv','w'))
  local pcs=assert(io.open(output..'/sprite-bus-pcs.csv','w'))
  local per_frame
  if os.getenv('WHPR_SPRITE_PC_FRAME_TRACE')=='1' then
    per_frame=assert(io.open(output..'/sprite-bus-frame-pcs.csv','w'))
    per_frame:write('segment,frame,pc,kind,region,count\n')
  end
  csv:write('segment,frame,address,data,modulo,reads,scb1,scb2,scb3,scb4,other,first_cycle,last_cycle,minimum_data_gap\n')
  pcs:write('pc,kind,count\n')
  local function empty() return {address=0,data=0,modulo=0,reads=0,scb1=0,scb2=0,scb3=0,scb4=0,other=0} end
  local counts,totals,frame_pcs,frame_setup=empty(),{},{},{}
  local frame_regions={}
  local started, first,last,prev_data,min_gap=false,nil,nil,nil,nil
  local frames, accesses=0,0
  local tail_checks,tail_bad,frame_tail_checks,frame_tail_bad=0,0,0,0
  local function observe(kind,value,mask)
    if not started then return end
    local pc=cpu.state.CURPC.value
    if not (pc>=0xbb5e and pc<=0xce80) then return end
    local now=h.m.time:as_double()
    first=first or now;last=now
    counts[kind]=counts[kind]+1
    local key=string.format('%06x,%s',pc,kind)
    frame_pcs[key]=(frame_pcs[key] or 0)+1
    if kind=='address' or kind=='modulo' then
      local item=kind=='address' and address or modulo
      local s=frame_setup[key] or {count=0,same=0,partial=0}
      s.count=s.count+1
      if mask~=0xffff then s.partial=s.partial+1
      elseif (item:read(0)&0xffff)==(value&0xffff) then s.same=s.same+1 end
      frame_setup[key]=s
    end
    local region='-'
    if kind=='data' then
      local addr=address:read(0)
      if pc==0xbc04 then
        local idx=cpu.state.D3.value&0xffff
        frame_tail_checks=frame_tail_checks+1
        if idx>0x3fe or idx%2~=0 or addr~=0x8200+idx//2 or (modulo:read(0)&0xffff)~=1 then
          frame_tail_bad=frame_tail_bad+1
        end
      end
      region=addr<0x8000 and 'scb1' or addr<0x8200 and 'scb2' or addr<0x8400 and 'scb3' or addr<0x8600 and 'scb4' or 'other'
      counts[region]=counts[region]+1
      if prev_data then local delta=math.floor((now-prev_data)*12000000+0.5);min_gap=math.min(min_gap or delta,delta) end
      prev_data=now
    end
    if per_frame then
      local rk=key..','..region
      frame_regions[rk]=(frame_regions[rk] or 0)+1
    end
  end
  local taps={
    mem:install_write_tap(0x3c0000,0x3c0001,'sprite-bus-address',function(_,data,mask)observe('address',data,mask)end),
    mem:install_write_tap(0x3c0002,0x3c0003,'sprite-bus-data',function()observe('data')end),
    mem:install_write_tap(0x3c0004,0x3c0005,'sprite-bus-modulo',function(_,data,mask)observe('modulo',data,mask)end),
    mem:install_read_tap(0x3c0000,0x3c0003,'sprite-bus-read',function()observe('reads')end),
  }
  local function flush(segment,frame,start)
    if start then
      local first_cycle=first and math.floor((first-start)*12000000+0.5) or -1
      local last_cycle=last and math.floor((last-start)*12000000+0.5) or -1
      csv:write(string.format('%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n',segment,frame,counts.address,counts.data,counts.modulo,counts.reads,counts.scb1,counts.scb2,counts.scb3,counts.scb4,counts.other,first_cycle,last_cycle,min_gap or -1))
      for k,v in pairs(frame_pcs) do totals[k]=(totals[k] or 0)+v end
      if per_frame then
        local keys={};for k in pairs(frame_regions) do keys[#keys+1]=k end;table.sort(keys)
        for _,k in ipairs(keys) do
          per_frame:write(string.format('%d,%d,%s,%d\n',segment,frame,k,frame_regions[k]))
        end
      end
      local keys={};for k in pairs(frame_setup) do keys[#keys+1]=k end;table.sort(keys)
      for _,k in ipairs(keys) do
        local v=frame_setup[k]
        setup:write(string.format('%d,%d,%s,%d,%d,%d\n',segment,frame,k,v.count,v.same,v.partial))
      end
      tail_checks=tail_checks+frame_tail_checks;tail_bad=tail_bad+frame_tail_bad
      frames=frames+1;accesses=accesses+counts.address+counts.data+counts.modulo+counts.reads
    end
    counts=empty();frame_pcs={};frame_setup={};frame_regions={};frame_tail_checks,frame_tail_bad=0,0;first,last,prev_data,min_gap=nil,nil,nil,nil
    started=segment~=nil
  end
  local stop=emu.add_machine_stop_notifier(function()
    local keys={};for k in pairs(totals) do keys[#keys+1]=k end;table.sort(keys)
    for _,k in ipairs(keys) do pcs:write(k..','..totals[k]..'\n') end
    if per_frame then assert(per_frame:close()) end
    assert(csv:close());assert(pcs:close());assert(setup:close());print('SPRITE_BUS_SCOPE v=2 ranges=bb5e-ce80');print(string.format('SPRITE_TAIL checks=%d bad=%d',tail_checks,tail_bad));print(string.format('SPRITE_BUS frames=%d accesses=%d',frames,accesses))
  end)
  return {flush=flush,taps=taps,stop=stop}
end

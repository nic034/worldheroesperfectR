return function(h)
  local dm=os.getenv("DM")=="1"
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  if dm then h.p1(1900,"Right",8) end
  h.p1(1950,"A",8)
  h.p1(2650,"Right",200)
  for f=2660,3200,6 do h.p1(f,"C",3) end
  h.at(2700,function() h.mem:write_u8(0x10610c,2); h.mem:write_u8(0x10610d,2) end)
  local last=""
  for f=2600,4400 do h.at(f,function() local m=h.mem
    local s=string.format("2P st66 %04x 60da %04x vie %02x 6026 %02x | 1P st66 %04x | 41da %02x 3004 %02x 41dc %04x 4122 %02x",
      m:read_u16(0x106166),m:read_u16(0x1061da),m:read_u8(0x10610c),m:read_u8(0x106126),m:read_u16(0x106066),m:read_u8(0x10c1da),m:read_u8(0x10b004),m:read_u16(0x10c1dc),m:read_u8(0x10c122))
    local k=s:gsub("41dc %x+","")
    if k~=last then print("f"..f.." "..s); last=k end end) end
  for i=0,5 do h.snap(2800+i*120,"/home/claude/snap/pko"..i..".png") end
  h.exit(4400)
end

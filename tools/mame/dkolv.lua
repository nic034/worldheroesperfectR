return function(h)
  local who=os.getenv("WHO") or "2"
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  if who=="2" then
    h.p1(2650,"Right",200)
    for f=2660,3100,6 do h.p1(f,"C",3) end
    h.at(2700,function() h.mem:write_u8(0x10610c,2); h.mem:write_u8(0x10e216,tonumber(os.getenv("LV") or "0")) end)
  else
    h.at(2700,function() h.mem:write_u8(0x10600c,2) end)
    for f=2900,4600 do local k=f%8
      if k==0 then h.p1(f,"Left",3) elseif k==4 then h.p1(f,"Right",3) end
      if k%2==0 then h.p1(f,"A",1) end end
  end
  local last=""
  for f=2600,4800 do h.at(f,function() local m=h.mem
    local s=string.format("1P %04x vie %02x ch %d | 2P %04x vie %02x ch %d | 41da %02x CNT %02x CTIM %04x 6027 %02x/%02x 4120 %02x",
      m:read_u16(0x1060da),m:read_u8(0x10600c),m:read_u8(0x106026),m:read_u16(0x1061da),m:read_u8(0x10610c),m:read_u8(0x106126),
      m:read_u8(0x10c1da),m:read_u8(0x105f06),m:read_u16(0x105f0a),m:read_u8(0x106027),m:read_u8(0x106127),m:read_u8(0x10c120))
    local k=s:gsub("CTIM %x+",""):gsub("6027 %x+/%x+","")
    if k~=last then print("f"..f.." "..s); last=k end end) end
  for i=0,9 do h.snap(2760+i*180,"/home/claude/snap/dko"..who.."_"..i..".png") end
  h.exit(4800)
end

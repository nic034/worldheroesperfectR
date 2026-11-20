return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  h.at(2700,function() h.mem:write_u8(0x105f0f,1) end)
  local last=""
  for f=2695,2800 do h.at(f,function() local m=h.mem
    local s=string.format("P2 %04x vie %02x/%02x 6050 %04x 60d6 %02x 6044 %02x%02x 6046 %02x | P1 vie %02x",m:read_u16(0x1061da),m:read_u8(0x10610c),m:read_u8(0x10610d),m:read_u16(0x106150),m:read_u8(0x1061d6),m:read_u8(0x106144),m:read_u8(0x106145),m:read_u8(0x106146),m:read_u8(0x10600c))
    if s~=last then print("f"..f.." "..s); last=s end end) end
  for i=0,3 do h.snap(2702+i*6,"/home/claude/snap/thit"..i..".png") end
  h.exit(2802)
end

return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  for f=2372,2400 do h.at(f,function()
    local m=h.mem
    for a=0x100000,0x10ff80,0x80 do
      local t=m:read_u8(a+0x28); local id=m:read_u16(a+8)
      if t~=0 and (id&1)==1 then print(string.format("f%d obj %06x 28=%02x 8=%04x 4=%08x 0=%08x",h.frame(),a,t,id,m:read_u32(a+4),m:read_u32(a))) end
    end end) end
  h.exit(2401)
end

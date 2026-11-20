return function(h)
  for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,0x1c) end) end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  h.p1(2650,"Left",600)
  for f=2620,4000,60 do h.at(f,function() local m=h.mem print(string.format("f%d x %04x/%04x 4104 %04x 4106 %04x p2pat %04x step %02x in %02x",f,m:read_u16(0x100002),m:read_u16(0x100102),m:read_u16(0x10c104),m:read_u16(0x10c106),m:read_u16(0x106500),m:read_u8(0x106502),m:read_u8(0x106506))) end) end
  h.exit(4001)
end

return function(h)
  local ov=os.getenv("OV"); if ov=="" then ov=nil end
  if ov then for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,tonumber(ov,16)) end) end end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  for i=0,5 do h.snap(2300+i*100,"/home/claude/snap/nat"..(ov or "n").."_"..i..".png") end
  for f=2200,2800,50 do h.at(f+400,function() local m=h.mem
    print(string.format("f%d stage %02x 7e %02x%02x bank? c100 %04x %04x",f,m:read_u8(0x10b005),m:read_u8(0x105f7e),m:read_u8(0x105f7f),m:read_u16(0x10c100),m:read_u16(0x10c108))) end) end
  h.exit(3201)
end

return function(h)
  local dm=os.getenv("DM")=="1"
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  if dm then h.p1(1900,"Right",8) end
  h.p1(1950,"A",8)
  for f=2300,4400,300 do h.at(f,function() local m=h.mem
     print(string.format("f%d dmtime %04x t4109 %02x 1P %02x 2P %02x 41da %02x",f,m:read_u16(0x105f04),m:read_u8(0x10c109),m:read_u8(0x10600c),m:read_u8(0x10610c),m:read_u8(0x10c1da))) end) end
  for i=0,3 do h.snap(2500+i*600,"/home/claude/snap/b2/tm"..(dm and "d" or "n")..i..".png") end
  h.exit(4402)
end

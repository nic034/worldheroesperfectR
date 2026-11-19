return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  h.p1(2500,"Left",250)
  h.at(2900,function() print(string.format("DMflag %02x stage %02x",h.mem:read_u8(0x105f00),h.mem:read_u8(0x10b005))) end)
  h.snap(2450,os.getenv("S1")); h.snap(2900,os.getenv("S2"))
  h.exit(2902)
end

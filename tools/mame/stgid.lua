return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  for f=2600,3000,100 do h.at(f,function() local m=h.mem
    local t={} for a=0x10c100,0x10c10e,2 do t[#t+1]=string.format("%04x",m:read_u16(a)) end
    print(string.format("f%d stage %02x opp %02x c100: %s",f,m:read_u8(0x10b005),m:read_u8(0x106104),table.concat(t," "))) end) end
  h.exit(3001)
end

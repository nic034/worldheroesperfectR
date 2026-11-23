return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  h.at(2700,function() h.mem:write_u8(0x10600c,2) end)
  for i=0,15 do h.snap(2690+i*5,"/home/claude/snap/dkn_"..i..".png") end
  for f=2690,2770,2 do h.at(f,function() local m=h.mem
    local t={} for a=0x10c0f0,0x10c11e,2 do t[#t+1]=string.format("%04x",m:read_u16(a)) end
    print(string.format("f%d %s",f,table.concat(t," "))) end) end
  h.exit(2771)
end

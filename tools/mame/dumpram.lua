return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  h.at(2600,function() local f=io.open("/tmp/ram.bin","wb"); for a=0x10e900,0x10ebff do f:write(string.char(h.mem:read_u8(a))) end; f:close() end)
  h.exit(2601)
end

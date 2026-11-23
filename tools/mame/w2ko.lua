return function(h)
  h.hold(700,":AUDIO_COIN","Coin 1",30); h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end
  h.p1(1300,"Right",8); h.p1(1350,"A",8)
  local T=tonumber(os.getenv("T") or "2300")
  h.at(T,function() h.mem:write_u8(0x10600c,2) end)
  for f=T-200,T+300,10 do h.at(f,function() local m=h.mem print(string.format("f%d 600c %02x/%02x 4131 %02x 4137 %02x",f,m:read_u8(0x10600c),m:read_u8(0x10610c),m:read_u8(0x10c131),m:read_u8(0x10c137))) end) end
  for i=0,23 do h.snap(T+i*5,"/home/claude/snap/w2k_"..i..".png") end
  h.exit(T+121)
end

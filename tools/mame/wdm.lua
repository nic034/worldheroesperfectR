return function(h)
  h.hold(700,":AUDIO_COIN","Coin 1",30)
  h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end
  h.p1(1300,"Right",8); h.p1(1350,"A",8)
  h.at(1500,function() print(string.format("4131=%02x 3005=%02x",h.mem:read_u8(0x10c131),h.mem:read_u8(0x10b005))) end)
  h.at(2400,function() print(string.format("4131=%02x 3005=%02x",h.mem:read_u8(0x10c131),h.mem:read_u8(0x10b005))) end)
  for i=0,19 do h.snap(1150+i*80,"/home/claude/snap/wdm/"..i..".png") end
  h.exit(2800)
end

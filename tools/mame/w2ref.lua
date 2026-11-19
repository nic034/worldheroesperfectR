return function(h)
  h.hold(700,":AUDIO_COIN","Coin 1",30)
  h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end
  h.p1(1300,"Right",8); h.p1(1350,"A",8)
  h.p1(1700,"Left",500); h.p1(2210,"Right",700)
  for i=0,5 do h.snap(1600+i*250,"/home/claude/snap/w2ref"..i..".png") end
  h.exit(3000)
end

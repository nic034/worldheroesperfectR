return function(h)
  h.hold(700,":AUDIO_COIN","Coin 1",30)
  h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end
  h.p1(1300,"Right",8); h.p1(1350,"A",8); h.p1(1800,"Left",400); h.p1(2210,"Right",400)
  local seen={}
  local lo,hi=tonumber(os.getenv("A0"),16),tonumber(os.getenv("A1"),16)
  for f=1360,2600,20 do h.at(f,function() _G["t"..f]=h.mem:install_read_tap(lo,hi,"x"..f,function(off,data,mask)
      local pc=h.cpu.state["CURPC"].value; local k=string.format("%06x<-%06x",off,pc)
      if not seen[k] then seen[k]=h.frame(); print("f"..h.frame().." "..k) end end) end) end
  h.exit(2602)
end

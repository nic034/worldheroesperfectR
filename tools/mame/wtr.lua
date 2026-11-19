return function(h)
  local dm = os.getenv("DM")=="1"
  local t0=tonumber(os.getenv("T0") or "1900"); local t1=tonumber(os.getenv("T1") or "1960")
  h.hold(700,":AUDIO_COIN","Coin 1",30)
  h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end
  if dm then h.p1(1300,"Right",8) end
  h.p1(1350,"A",8)
  h.at(t0,function() print(string.format("4131=%02x 3005=%02x",h.mem:read_u8(0x10c131),h.mem:read_u8(0x10b005))); h.m.debugger:command("trace "..os.getenv("TF")..",maincpu,noloop") end)
  h.at(t1,function() h.m.debugger:command("trace off") end)
  h.exit(t1+2)
end

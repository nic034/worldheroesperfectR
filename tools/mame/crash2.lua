return function(h)
  local S=tonumber(os.getenv("S"),16)
  for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,S) end) end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  h.p1(2600,"Left",420)
  local cpu=h.m.devices[":maincpu"]; local done=false
  local TR=tonumber(os.getenv("TR") or "0")
  if TR>0 then h.at(TR,function() h.m.debugger:command("trace /tmp/crash.tr,maincpu,noloop,{tracelog \"A0=%08X A5=%08X D3=%08X \",a0,a5,d3}") end) end
  for f=1000,4200 do h.at(f,function() local pc=cpu.state["CURPC"].value
    if not done and pc>=0xc00000 then done=true; print(string.format("BIOS at f%d pc %06x",f,pc)) end end) end
  h.exit(TR>0 and TR+2 or 4200)
end

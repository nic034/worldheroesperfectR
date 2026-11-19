return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1950,"A",8)
  for f=2400,3400,7 do h.p1(f,({"A","B","C","D"})[(f%4)+1],3) end
  local seen={}
  h.at(300,function() _G.w=h.mem:install_write_tap(0x108500,0x10852f,"w",function(off,data,mask) local k=string.format("%06x<-%06x",off,h.cpu.state["CURPC"].value) if not seen[k] then seen[k]=1 print(k) end end) end)
  h.exit(3400)
end

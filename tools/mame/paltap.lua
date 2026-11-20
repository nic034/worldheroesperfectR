-- écritures dans la palette 0xF4 (0x401E80-0x401E9F) pendant un combat DM
return function(h)
  for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,0x19) end) end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  local W={}
  h.at(1500,function() _G.pt=h.mem:install_write_tap(0x401e80,0x401e9f,"pt",function(off,data,mask)
     local pc=h.cpu.state["CURPC"].value; local k=string.format("%06x",pc); W[k]=(W[k] or 0)+1 end) end)
  for f=2600,4000,6 do h.p1(f,"C",3) end
  h.at(4500,function() for k,v in pairs(W) do print("PAL "..k.." "..v) end end)
  h.exit(4501)
end

return function(h)
  local S=os.getenv("S")
  if S then for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,tonumber(S,16)) end) end end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  for f=2100,3000,6 do h.p1(f,(f//6)%3==0 and "A" or "B",2) end
  for f=2100,3000,90 do h.p1(f,(f//90)%2==0 and "Left" or "Right",40) end
  h.at(3000,function() h.mem:write_u8(0x10610c,2) end)
  for f=3000,3600,4 do h.p1(f,"C",2) end
  local cpu=manager.machine.devices[":maincpu"]
  local pcs={}
  h.at(1500,function() _G.vt3=h.mem:install_write_tap(0x3c0000,0x3c0003,"v",function(off,data,mask)
    local pc=cpu.state["CURPC"].value
    if pc>=0x10e000 and pc<0x110000 then return end
    local k=string.format("%06x %s",pc,(off&2)==0 and "A" or "D")
    pcs[k]=(pcs[k] or 0)+1 end) end)
  h.at(5200,function() for k,n in pairs(pcs) do print("P "..k.." "..n) end end)
  h.exit(5201)
end

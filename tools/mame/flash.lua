return function(h)
  local dm=os.getenv("DM")=="1"
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  if dm then h.p1(1900,"Right",8) end
  h.p1(1950,"A",8)
  h.at(2700,function() h.mem:write_u8(0x10600c,2) end)
  local cpu=h.cpu; local seen={}
  h.at(2690,function()
    _G.f1=h.mem:install_write_tap(0x3a0000,0x3a001f,"sys",function(off,data,mask) local k=string.format("SYS %06x off %02x d %04x",cpu.state["CURPC"].value,off&0x1f,data) if not seen[k] then seen[k]=1 print("f"..manager.machine.screens[":screen"]:frame_number().." "..k) end end)
    _G.f2=h.mem:install_write_tap(0x401ffe,0x401fff,"bd",function(off,data,mask) local k=string.format("BACK %06x d %04x",cpu.state["CURPC"].value,data) if not seen[k] then seen[k]=1 print("f"..manager.machine.screens[":screen"]:frame_number().." "..k) end end)
  end)
  h.exit(2760)
end

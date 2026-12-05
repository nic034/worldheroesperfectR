return function(h)
  if not h.aes and os.getenv("GAME") ~= "wh2" then h.coin(480); h.coin(580) end
  local dm=os.getenv("DM")=="1"
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  if dm then h.p1(1900,"Right",8) end
  h.p1(1950,"A",8)
  h.at(400,function()
    _G.bt=h.mem:install_write_tap(0x2ffff0,0x2fffff,"bank",function(off,data,mask)
      print(string.format("f%d BANK %04x pc=%06x",h.frame(),data,h.cpu.state["CURPC"].value))
    end)
  end)
  h.at(3590,function() print(string.format("DMflag %02x stage %02x",h.mem:read_u8(0x105f00),h.mem:read_u8(0x10b005))) end)
  for i=0,11 do h.snap(2400+i*100,"/home/claude/snap/b2/"..(dm and "d" or "n")..i..".png") end
  h.exit(3600)
end

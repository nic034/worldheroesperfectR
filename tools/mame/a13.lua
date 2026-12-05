return function(h)
  if not h.aes and os.getenv("GAME") ~= "wh2" then h.coin(480); h.coin(580) end
  for k=0,8 do h.start1(500+k*60,8) end
  h.start2(1000,8); h.start2(1060,8)
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  for k=0,6 do h.p2(1120+k*40,"A",8) end
  h.p1(1700,"Right",8); h.p1(1750,"A",8); h.p2(1760,"A",8)
  h.at(5,function()
    _G.bt=h.mem:install_write_tap(0x2ffff0,0x2fffff,"bank",function(off,data,mask)
      if data~=0 or h.frame()>1300 then print(string.format("f%d BANK %04x",h.frame(),data)) end
    end)
  end)
  h.at(2990,function() print(string.format("DMflag %02x sel %02x players %02x",h.mem:read_u8(0x105f00),h.mem:read_u8(0x105f01),h.mem:read_u8(0x10b408))) end)
  for i=0,15 do h.snap(1300+i*110,"/home/claude/snap/b2_"..i..".png") end
  h.exit(3000)
end

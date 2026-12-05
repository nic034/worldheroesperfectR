-- P2 joins during mode select
return function(h)
  if not h.aes and os.getenv("GAME") ~= "wh2" then h.coin(480); h.coin(580) end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.start2(1600,8)
  for k=0,15 do h.p2(1700+k*40,"A",8) end
  for k=0,15 do h.p1(1720+k*40,"A",8) end
  h.at(5,function() _G.bt=h.mem:install_write_tap(0x2ffff0,0x2fffff,"b",function(o,d) print("f"..h.frame().." BANK "..d) end) end)
  for i=0,5 do h.snap(1650+i*250,"/home/claude/snap/vt2_"..i..".png") end
  h.exit(3200)
end

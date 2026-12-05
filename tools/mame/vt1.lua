-- timeout: no input during mode select
return function(h)
  if not h.aes and os.getenv("GAME") ~= "wh2" then h.coin(480); h.coin(580) end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.at(5,function() _G.bt=h.mem:install_write_tap(0x2ffff0,0x2fffff,"b",function(o,d) print("f"..h.frame().." BANK "..d) end) end)
  h.at(2600,function() print(string.format("DM=%02x",h.mem:read_u8(0x105f00))) end)
  h.snap(2600,"/home/claude/snap/vt1.png")
  h.exit(2601)
end

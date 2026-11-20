return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  for i=0,15 do h.snap(2600+i*15,"/home/claude/snap/ni_"..i..".png") end
  local last=""
  for f=2500,2850 do h.at(f,function() local s=string.format("4120 %02x 3057 %02x 3005 %02x dm %02x",h.mem:read_u8(0x10c120),h.mem:read_u8(0x10b057),h.mem:read_u8(0x10b005),h.mem:read_u8(0x105f02)); if s~=last then print("f"..f.." "..s); last=s end end) end
  h.exit(2850)
end

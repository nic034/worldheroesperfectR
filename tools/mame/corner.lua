-- K.-O. du joueur 2 (ordinateur) en DM : le joueur 1 doit sauter vers le coin opposé pendant le compte
return function(h)
  for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,0x1c) end) end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  h.p1(2650,"Right",200)
  for f=2660,2800,6 do h.p1(f,"C",3) end
  h.at(2700,function() h.mem:write_u8(0x10610c,2) end)
  local last=""
  for f=2700,3500 do h.at(f,function() local m=h.mem
    local s=string.format("cnt %02x c46 %02x x %04x/%04x y %04x/%04x in %02x 6005 %02x/%02x",m:read_u8(0x105f06),m:read_u8(0x105f07),m:read_u16(0x100002),m:read_u16(0x100102),m:read_u16(0x100000),m:read_u16(0x100100),m:read_u8(0x106000),m:read_u8(0x106005),m:read_u8(0x106105))
    if s~=last and f%4==0 then print("f"..f.." "..s); last=s end end) end
  for i=0,7 do h.snap(2800+i*30,"/home/claude/snap/cor_"..i..".png") end
  h.exit(3100)
end

-- fin de combat DM gagnée par le joueur 1 : P2 (ordinateur) à 3e chute, vie faible ; images après la fin du compte
return function(h)
  for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,0x1c) end) end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  h.p1(2650,"Left",300)
  h.at(2700,function() h.mem:write_u8(0x10600c,0xe9); h.mem:write_u8(0x10610c,0x05); h.mem:write_u16(0x105f04,0x0003) end)
  local t0=nil; local n=0; local last=""
  for f=2600,9000 do h.at(f,function() local m=h.mem
    local c=m:read_u8(0x105f06)
    local RA=nil; for a=0x100000,0x10fff0,0x40 do local hd=m:read_u32(a+4); if hd>=0x2fa000 and hd<0x2fb000 then RA=a break end end
    local s=string.format("in %02x st %04x c46 %02x x %04x/%04x ref %s cnt %02x 41da %02x 4130 %02x 4131 %02x 3055 %02x 3004 %02x vie %02x/%02x",m:read_u8(0x106100),m:read_u16(0x1061da),m:read_u8(0x105f07),m:read_u16(0x100002),m:read_u16(0x100102),RA and (m:read_u16(RA+0x56).."/"..m:read_u16(RA+0x54)) or "-",c,m:read_u8(0x10c1da),m:read_u8(0x10c130),m:read_u8(0x10c131),m:read_u8(0x10b055),m:read_u8(0x10b004),m:read_u8(0x10600c),m:read_u8(0x10610c))
    if s~=last then print("f"..f.." "..s); last=s end
    if t0==nil and m:read_u8(0x10c1da)==3 then t0=f-60 end
    if t0 and (f-t0)%15==0 and n<40 then h.m.screens[":screen"]:snapshot("/home/claude/snap/tov_"..n..".png"); n=n+1 end
    if n>=40 then h.m:exit() end
  end) end
  h.exit(3100)
end

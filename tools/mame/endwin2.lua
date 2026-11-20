-- WH2 : fin de combat DM gagnée par le joueur 1 (P2 à 3e chute, vie faible)
return function(h)
  h.hold(700,":AUDIO_COIN","Coin 1",30); h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end
  h.p1(1300,"Right",8); h.p1(1350,"A",8)
  h.p1(2150,"Left",500)
  
  h.at(2300,function() h.mem:write_u8(0x106126,2); h.mem:write_u8(0x10600c,0xe9); h.mem:write_u8(0x10610c,0x05); h.mem:write_u16(0x10c108,0x0003) end)
  local t0=nil; local n=0; local last=""
  for f=2100,9000 do h.at(f,function() local m=h.mem
    local c=m:read_u8(0x10c137)
    local RA=nil; for a=0x100000,0x10fff0,0x40 do local hd=m:read_u32(a+4); if hd>=0x4f8e6 and hd<0x4febc then RA=a break end end
    local s=string.format("cnt %02x 41da %02x 4146 %02x 4130 %02x 3004 %02x vie %02x/%02x ref %s x %04x/%04x 4104 %04x 4106 %04x",c,m:read_u8(0x10c1da),m:read_u8(0x10c146),m:read_u8(0x10c130),m:read_u8(0x10b004),m:read_u8(0x10600c),m:read_u8(0x10610c),RA and (m:read_u16(RA+0x56).."/"..m:read_u16(RA+0x54)) or "-",m:read_u16(0x100002),m:read_u16(0x100102),m:read_u16(0x10c104),m:read_u16(0x10c106))
    if s~=last then print("f"..f.." "..s); last=s end
    if t0==nil and m:read_u8(0x10c1da)==3 then t0=f-60 end
    if t0 and (f-t0)%15==0 and n<40 then h.m.screens[":screen"]:snapshot("/home/claude/snap/win2_"..n..".png"); n=n+1 end
    if n>=40 then h.m:exit() end
  end) end
  h.exit(9000)
end

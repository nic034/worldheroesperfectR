-- Sauts vers le coin pendant le compte (DM) : comme corner.lua, mais le joueur à terre est placé au coin gauche
-- juste avant le compte pour que le joueur debout doive traverser tout le terrain (comparable à WH2 corner2.lua).
return function(h)
  for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,0x1c) end) end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  h.p1(2650,"Right",200)
  for f=2660,2800,6 do h.p1(f,"C",3) end
  h.at(2700,function() h.mem:write_u8(0x10610c,2) end)
  local last=""; local armed=false; local n=0
  for f=2700,4200 do h.at(f,function() local m=h.mem
    if f==2898 then armed=true; m:write_u16(0x100102,0x5900); m:write_u16(0x100002,0x6000) end
    local s=string.format("cnt %02x c46 %02x x %04x/%04x y %04x/%04x",m:read_u8(0x105f06),m:read_u8(0x105f07),m:read_u16(0x100002),m:read_u16(0x100102),m:read_u16(0x100000),m:read_u16(0x100100))
    if m:read_u8(0x105f07)~=0 and f%4==0 and s~=last then print("f"..f.." "..s); last=s; n=n+1 end
    if armed and m:read_u8(0x105f07)==0 and n>3 then print("fin f"..f); h.m:exit() end end) end
  h.exit(4200)
end

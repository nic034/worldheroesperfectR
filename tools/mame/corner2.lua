return function(h)
  h.hold(700,":AUDIO_COIN","Coin 1",30); h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end
  h.p1(1300,"Right",8); h.p1(1350,"A",8)
  local last=""; local n=0
  for f=2100,9000 do h.at(f,function() local m=h.mem
    local s=string.format("cnt %02x c46 %02x x %04x/%04x y %04x/%04x 4102 %04x",m:read_u8(0x10c137),m:read_u8(0x10c146),m:read_u16(0x100002),m:read_u16(0x100102),m:read_u16(0x100000),m:read_u16(0x100100),m:read_u16(0x10c102))
    if m:read_u8(0x10c146)~=0 and f%4==0 and s~=last then print("f"..f.." "..s); last=s; n=n+1 end
    if n>40 then h.m:exit() end end) end
  h.exit(9000)
end

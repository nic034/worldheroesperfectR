return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  h.at(2700,function() h.mem:write_u8(0x10600c,2) end)
  for f=2720,2750,1 do h.at(f,function() local m=h.mem
    local nz=0 for a=0x400000,0x401fff,2 do if m:read_u16(a)&0x7fff~=0 then nz=nz+1 end end
    print(string.format("f%d palnz %d p1life %02x CNT %02x 4120 %02x 41da %02x 600c %02x/%02x 6000 %02x/%02x 6a06 %08x",f,nz,m:read_u8(0x10600c),m:read_u8(0x105f06),m:read_u8(0x10c120),m:read_u8(0x10c1da),m:read_u8(0x10600c),m:read_u8(0x10610c),m:read_u8(0x106000),m:read_u8(0x106100),m:read_u32(0x10ea06))) end) end
  h.exit(2751)
end

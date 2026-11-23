return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  h.at(2700,function() h.mem:write_u8(0x10600c,2) end)
  local n=0
  h.at(2600,function() _G.vt3=h.mem:install_write_tap(0x3c000c,0x3c000d,"ack",function(off,data,mask) if data==2 then n=n+1 end end) end)
  for f=2705,2760 do h.at(f,function() local m=h.mem
    print(string.format("f%d RASOK %02x DMACT %02x 2c2 %04x 52c %04x %04x %04x %04x irq %d 4120 %02x CNT %02x 3050 %02x 0286 %02x",f,m:read_u8(0x105f0d),m:read_u8(0x105f02),m:read_u16(0x1082c2),m:read_u16(0x10852c),m:read_u16(0x10852e),m:read_u16(0x108530),m:read_u16(0x108532),n,m:read_u8(0x10c120),m:read_u8(0x105f06),m:read_u8(0x10b050),m:read_u8(0x108286))); n=0 end) end
  h.exit(2761)
end

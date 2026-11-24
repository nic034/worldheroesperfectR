local base=dofile("scripts/stg.lua")
return function(h)
  for f=2050,2400,50 do h.at(f,function() print(string.format("F %d 300f=%02x 216=%04x 21a=%04x",f,h.mem:read_u8(0x10b00f),h.mem:read_u16(0x108216),h.mem:read_u16(0x10821a))) end) end
  base(h)
end

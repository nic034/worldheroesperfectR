local base=dofile("scripts/stg.lua")
return function(h)
  for f=2100,3300,300 do h.at(f,function() local m=h.mem print(string.format("B %d st %02x 4100 %04x %04x %04x %04x x1 %04x x2 %04x 3012 %04x 3014 %04x",f,m:read_u8(0x10b005),m:read_u16(0x10c100),m:read_u16(0x10c102),m:read_u16(0x10c104),m:read_u16(0x10c106),m:read_u16(0x100002),m:read_u16(0x100102),m:read_u16(0x10b012),m:read_u16(0x10b014))) end) end
  base(h)
end

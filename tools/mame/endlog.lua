-- journal de fin de combat DM (joueur 1 inactif) : variables de fin de round et état de l'arbitre
return function(h)
  local g=os.getenv("GAME"); local S=tonumber(os.getenv("S") or "0",16)
  local CNTA
  if g=="wh2" then
    CNTA=0x10c137
    h.hold(700,":AUDIO_COIN","Coin 1",30); h.hold(780,":AUDIO_COIN","Coin 1",30)
    h.start1(860,10); h.start1(1000,10)
    for k=0,2 do h.p1(1050+k*30,"A",8) end
    h.p1(1300,"Right",8); h.p1(1350,"A",8)
  else
    CNTA=0x105f06
    for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,S) end) end
    for k=0,8 do h.start1(500+k*60,8) end
    for k=0,6 do h.p1(1100+k*40,"A",8) end
    h.p1(1900,"Right",8); h.p1(1950,"A",8)
  end
  local last=""; local RA=nil; local stop=nil
  for f=2000,9000 do h.at(f,function() local m=h.mem
    if RA==nil or (f%60)==0 then
      RA=nil
      for a=0x100000,0x10fff0,0x40 do local hd=m:read_u32(a+4)
        if (g=="wh2" and hd>=0x4f8e6 and hd<0x4febc) or (g~="wh2" and hd>=0x2fa000 and hd<0x2fb000) then RA=a break end end
    end
    local rs=RA and string.format("ref %06x st %d an %d x %04x",RA,m:read_u16(RA+0x56),m:read_u16(RA+0x54),m:read_u16(RA+2)) or "ref -"
    local s=string.format("cnt %02x 41da %02x 4146 %02x 4130 %02x 4131 %02x 4123 %02x 3004 %02x 4120 %02x | %s",m:read_u8(CNTA),m:read_u8(0x10c1da),
      m:read_u8(g=="wh2" and 0x10c146 or 0x105f07),m:read_u8(0x10c130),m:read_u8(0x10c131),m:read_u8(0x10c123),m:read_u8(0x10b004),m:read_u8(0x10c120),rs)
    if s~=last then print("f"..f.." "..s); last=s end
    if stop==nil and m:read_u8(CNTA)==0xfd then stop=f+900 end
    if stop and f>stop then h.m:exit() end
  end) end
  h.exit(9000)
end

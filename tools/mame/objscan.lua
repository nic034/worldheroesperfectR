-- liste des objets actifs (pas 0x80 / 0x40, gestionnaire $4 dans la ROM) à des instants donnés ; GAME, T, FR (liste d'écarts)
return function(h)
  local g=os.getenv("GAME"); local S=tonumber(os.getenv("S") or "0",16)
  if g=="wh2" then
    h.hold(700,":AUDIO_COIN","Coin 1",30); h.hold(780,":AUDIO_COIN","Coin 1",30)
    h.start1(860,10); h.start1(1000,10)
    for k=0,2 do h.p1(1050+k*30,"A",8) end
    h.p1(1300,"Right",8); h.p1(1350,"A",8)
  else
    for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,S) end) end
    for k=0,8 do h.start1(500+k*60,8) end
    for k=0,6 do h.p1(1100+k*40,"A",8) end
    h.p1(1900,"Right",8); h.p1(1950,"A",8)
  end
  local T=tonumber(os.getenv("T"))
  for d in string.gmatch(os.getenv("FR"),"[-%d]+") do
    local f=T+tonumber(d)
    h.at(f,function() local m=h.mem; local out={}
      for a=0x100000,0x10fff0,0x40 do
        local hd=m:read_u32(a+4)
        if hd>=0x200 and hd<0x300000 and (hd%2)==0 then
          local fr=m:read_u16(a+8)
          out[#out+1]=string.format("%06x:%06x/%04x",a,hd,fr) end
      end
      print("OBJ f"..f.." "..table.concat(out," ")) end)
  end
  h.exit(T+tonumber(os.getenv("END") or "200"))
end

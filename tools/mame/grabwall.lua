-- Prise contre le mur sur le stage d'eau (WH2 0x3620A / WHP 0x4D136) : J1 avance vers la droite en continu et tente des
-- prises (avant + C) ; relevé image par image des deux joueurs.
-- GAME (wh2 ou autre), S (stage WHP forcé ; WH2 : rompath /tmp/w2s12), T (début, combat engagé), N (images, défaut 900)
-- sortie : f-T, puis pour J1 et J2 : x, vitesse $E, état relatif, prise $6058, tient ($605B WH2 / $6068 WHP), glisse
-- ($606C WH2 / 0x105F7A WHP R), vitesses demandées ($606A WH2 / 0x10EB64 WHP R)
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
  local T=tonumber(os.getenv("T")); local N=tonumber(os.getenv("N") or "900")
  h.p1(T,"Right",N)
  for k=0,(N-150)//24 do h.p1(T+150+k*24,"C",4) end
  local wh2=(g=="wh2")
  for f=T,T+N do h.at(f,function() local m=h.mem; local out={}
    for p=0,1 do local b=0x100000+p*0x100
      local gl=wh2 and m:read_u16(b+0x606c) or m:read_u16(0x105f7a+2*p)
      local hold=wh2 and m:read_u8(b+0x605b) or m:read_u16(b+0x6068)
      out[#out+1]=string.format("x=%04x vx=%04x st=%04x pr=%02x t=%04x gl=%04x",m:read_u16(b+2),m:read_u16(b+0xe),
        (m:read_u16(b+0x60da)-m:read_u16(b+0x64))&0xffff,m:read_u8(b+0x6058),hold,gl)
    end
    local rq=wh2 and string.format("%04x %04x",m:read_u16(0x100000+0x606a),m:read_u16(0x100100+0x606a))
      or string.format("%04x %04x",m:read_u16(0x10eb64),m:read_u16(0x10eb66))
    print(string.format("G %4d %s | %s | req %s",f-T,out[1],out[2],rq))
  end) end
  h.exit(T+N+1)
end

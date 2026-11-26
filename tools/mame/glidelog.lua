-- glisse dans l'eau : J1 marche à droite, s'arrête, marche à gauche, s'arrête ; relevé image par image
-- GAME (wh2 ou autre), S (stage WHP forcé), T (début de la séquence, combat engagé), N (images à relever, défaut 240)
-- sortie : f-T, x (a5+2), vitesse de script $E, état relatif, caméra $3014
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
  local T=tonumber(os.getenv("T")); local N=tonumber(os.getenv("N") or "240")
  h.p1(T,"Right",40); h.p1(T+100,"Left",40)
  for f=T-2,T+N do h.at(f,function() local m=h.mem; local b=0x100000
    print(string.format("G %4d x=%04x vx=%04x st=%04x cam=%04x y=%04x",f-T,m:read_u16(b+2),m:read_u16(b+0xe),
      (m:read_u16(b+0x60da)-m:read_u16(b+0x64))&0xffff,m:read_u16(0x10b014),m:read_u16(b)))
  end) end
  h.exit(T+N+1)
end

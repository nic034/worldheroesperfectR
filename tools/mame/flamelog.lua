-- relevé image par image de la victime d'un coup de piège (6050 = 0x98x WHP / 0x41x WH2)
-- GAME (wh2 ou autre), S (stage WHP forcé), T (début de la marche vers le mur), N (images à relever, défaut 160)
-- PAT=trap : motif de stgtrap.lua ; JUMP : sauts répétés vers le mur ; POKEF/POKEP/POKEDY : joueur soulevé à une image donnée
-- SNAP (préfixe des captures, toutes les 6 images de SNAP0 à SNAP0+48)
-- sortie : f-hit, joueur, état relatif ($60DA-$64), phase $60DC, image $8, palette forcée $20, y (a5), x $2, g = sol $4102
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
  local T=tonumber(os.getenv("T")); local N=tonumber(os.getenv("N") or "160"); local hit=nil; local vic=nil
  local PF=tonumber(os.getenv("POKEF") or "0")         -- POKEF / POKEP (1 ou 2) / POKEDY : soulever un joueur juste avant un coup connu
  if PF>0 then h.at(PF,function() local b=(os.getenv("POKEP")=="2") and 0x100100 or 0x100000
    h.mem:write_u16(b,h.mem:read_u16(b)+tonumber(os.getenv("POKEDY") or "800",16)) end) end
  local SNAP=os.getenv("SNAP")
  if os.getenv("PAT")=="trap" then           -- motif de stgtrap.lua : aller-retours vers chaque mur en frappant
    for k=0,5 do
      local f0=T+k*220
      h.p1(f0,(k%2==0) and "Left" or "Right",110)
      for f=f0+112,f0+214,8 do h.p1(f,((f//8)%2==0) and "A" or "B",3) end
    end
  else h.p1(T,"Left",420); h.p1(T+430,"Right",900) end
  if os.getenv("JUMP") then for k=0,12 do h.p1(T+k*32,"Up",6) end end
  for f=T,T+1400 do h.at(f,function() local m=h.mem
    for k,b in ipairs({0x100000,0x100100}) do
      local v=m:read_u16(b+0x6050)
      if hit==nil and ((v>=0x980 and v<0x9a0) or (v>=0x410 and v<0x414)) then hit=f; vic=b; print(string.format("HIT f%d J%d %04x",f,k,v)) end
    end
    if hit and f-hit<=N then
      local b=vic
      print(string.format("%4d st=%04x ph=%02x img=%04x p20=%02x y=%04x x=%04x vx=%04x vy=%04x g=%04x",f-hit,
        (m:read_u16(b+0x60da)-m:read_u16(b+0x64))&0xffff, m:read_u8(b+0x60dc), m:read_u16(b+8), m:read_u8(b+0x20),
        m:read_u16(b), m:read_u16(b+2), m:read_u16(b+0xe), m:read_u16(b+0x12), m:read_u16(0x10c102)))
      local S0=tonumber(os.getenv("SNAP0") or "0")
      if SNAP and (f-hit-S0)%6==0 and f-hit>=S0 and f-hit<=S0+48 then h.m.screens[":screen"]:snapshot(SNAP.."_"..(f-hit)..".png") end
    end
    if hit and f-hit==N then h.m:exit() end
  end) end
  h.exit(T+1400)
end

-- Empreintes des sprites de décor par position de couches, pour comparer WH2 et WHP R à position égale
-- (tools/analyse/bgsig.py). GAME = wh2 ou whp, S = stage WHP forcé (WHP R ; WH2 : rompath /tmp/w2sXX),
-- OUT = fichier de sortie, N = nombre d'images relevées (défaut 3000), T = début du combat.
-- Combat : J1 fait des allers-retours d'un mur à l'autre en sautant (même motif dans les deux jeux).
-- Par image : positions des trois couches ($222/$22E de a6, a6+4, a6+8, structures de WH2 0x2097B8) et compteurs
-- horizontaux du panorama ($21A, $21E : ±160 contre les murs), puis pour chaque
-- emplacement 1-81 (décors de WH2) une empreinte de : tuiles (WH2 dans WHP R : -0x40000), retournements, SCB3 (Y,
-- hauteur, chaînage ; emplacement de hauteur nulle = vide), SCB2 (réduction) et, hors chaînage, X (SCB4). La palette est ignorée (renumérotée par le
-- portage). Le X de l'emplacement 50 est ignoré : réécrit ligne à ligne par la perspective du sol.
return function(h)
  local g=os.getenv("GAME"); local S=tonumber(os.getenv("S") or "0",16); local OUT=assert(os.getenv("OUT"))
  local N=tonumber(os.getenv("N") or "3000"); local T
  if g=="wh2" then
    h.hold(700,":AUDIO_COIN","Coin 1",30); h.hold(780,":AUDIO_COIN","Coin 1",30)
    h.start1(860,10); h.start1(1000,10)
    for k=0,2 do h.p1(1050+k*30,"A",8) end
    h.p1(1300,"Right",8); h.p1(1350,"A",8)
    T=tonumber(os.getenv("T") or "1800")
  else
    local D=tonumber(os.getenv("D") or "0")             -- décalage des entrées (autre tirage des variantes aléatoires)
    for f=400,2400+D,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,S) end) end
    for k=0,8 do h.start1(500+k*60,8) end
    for k=0,6 do h.p1(1100+k*40,"A",8) end
    h.p1(1520+D,"Right",8); h.p1(1570+D,"A",8)
    T=tonumber(os.getenv("T") or "2300")
  end
  local f=T+2; local dir="Left"
  while f<T+N do h.p1(f,dir,400); for j=f+60,f+380,90 do h.p1(j,"Up",6) end; f=f+430; dir=(dir=="Left") and "Right" or "Left" end
  local m=h.m; local mem=h.mem
  local vram=emu.item(m.devices[":spritegen"].items["0/m_videoram"])
  local out=assert(io.open(OUT,"w"))
  local off=(g=="wh2") and 0 or 0x40000
  local snap={}; for v in string.gmatch(os.getenv("SNAP") or "","%d+") do snap[tonumber(v)]=true end
  emu.register_frame_done(function()
    local fr=h.frame(); if fr<T or fr>=T+N then return end
    local s={}
    for _,o in ipairs({0,4,8}) do s[#s+1]=string.format("%04x/%04x",mem:read_u16(0x108222+o),mem:read_u16(0x10822e+o)) end
    s[#s+1]=string.format("%04x/%04x",mem:read_u16(0x10821a),mem:read_u16(0x10821e))   -- compteurs horizontaux du panorama
    local sig=table.concat(s," ")
    local hs={}; local cols={}; local xe=0
    for sl=1,81 do
      do                                                     -- colonne : X effectif (chaînage : X précédent + 16) et tuiles seules
        local s3=vram:read(0x8200+sl); local hgt=s3&0x3f
        if (s3&0x40)==0 then xe=vram:read(0x8400+sl)>>7 else xe=(xe+16)%512 end
        local t2=0
        for r=0,math.min(hgt,32)-1 do
          local lo=vram:read(sl*64+2*r); local at=vram:read(sl*64+2*r+1)
          local t=lo|(((at>>4)&0xf)<<16); if t>=off then t=t-off end
          t2=(t2*1000003+t*4+(at&3)) % 4294967291
        end
        cols[sl]=string.format("%d:%x",xe,t2)
      end
      local s3=vram:read(0x8200+sl); local hgt=s3&0x3f
      if hgt==0 then hs[sl]="0" goto suivant end          -- emplacement vide (hauteur nulle) : invisible, contenu ignoré
      local acc=(s3*7+vram:read(0x8000+sl)) % 4294967291
      if (s3&0x40)==0 and sl~=50 then acc=(acc*131+(vram:read(0x8400+sl)>>7)) % 4294967291 end
      for r=0,math.min(hgt,32)-1 do
        local lo=vram:read(sl*64+2*r); local at=vram:read(sl*64+2*r+1)
        local t=lo|(((at>>4)&0xf)<<16); if t>=off then t=t-off end
        acc=(acc*1000003+t*4+(at&3)) % 4294967291
      end
      hs[sl]=string.format("%x",acc)
      ::suivant::
    end
    out:write(fr-T," ",sig,"|",table.concat(hs,","),"|",table.concat(cols,","),"\n")
    if snap[fr-T] then                                       -- SNAP = images à relever (VRAM .bin + capture .png)
      local b=assert(io.open(string.format("%s_%d.bin",OUT,fr-T),"wb"))
      for a=0,0x87ff do local v=vram:read(a); b:write(string.char(v>>8,v&0xff)) end; b:close()
      m.screens[":screen"]:snapshot(string.format("%s_%d.png",OUT,fr-T))
    end
  end)
  h.at(T+N+1,function() out:close(); m:exit() end)
end

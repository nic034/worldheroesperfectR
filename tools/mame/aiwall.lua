-- IA de l'ordinateur près des murs et des pièges (J2 = ordinateur, personnage imposé).
-- GAME (wh2 ou autre), S (stage WHP forcé ; WH2 : rompath /tmp/w2sXX), C (personnage de l'ordinateur, 0-18),
-- SIDE (L : J1 reste à gauche ; R : J1 marche jusqu'au mur droit, 700 images au plus, puis ne bouge plus),
-- N (images relevées depuis le début du combat, défaut 2400)
-- Sortie « AIW » : sur les seules images de combat en cours ($4120 = 0 : ni compte, ni K.-O.) : nombre de ces images,
-- images près du mur gauche (x < 0x6000) / droit (x >= 0xC000), images collées au mur (0x5400 / 0xCC00) ;
-- coups de piège reçus par l'ordinateur et par J1 (fronts du bit 6 de $60D6), image du premier compte (depuis le début du combat), vies
-- finales, personnage effectivement chargé (base $64).
return function(h)
  local wh2 = os.getenv("GAME") == "wh2"
  local S = tonumber(os.getenv("S") or "17", 16); local C = tonumber(os.getenv("C") or "0")
  local SIDE = os.getenv("SIDE") or "L"; local N = tonumber(os.getenv("N") or "2400")
  local R, A
  if wh2 then
    h.hold(700,":AUDIO_COIN","Coin 1",30); h.hold(780,":AUDIO_COIN","Coin 1",30)
    h.start1(860,10); h.start1(1000,10)
    for k=0,2 do h.p1(1050+k*30,"A",8) end
    R, A = 1300, 1350
  else
    for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,S) end) end
    for k=0,8 do h.start1(500+k*60,8) end
    for k=0,6 do h.p1(1100+k*40,"A",8) end
    R, A = 1900, 1950
  end
  h.p1(R,"Right",8); h.p1(A,"A",8)
  for f=A+10,A+600,2 do h.at(f,function() local v=h.mem:read_u8(0x106104)
    if v~=0 and v~=C+1 then h.mem:write_u8(0x106104,C+1) end end) end
  -- début du combat : premier passage de $4120 de non nul à 0 après le sélecteur, en combat ($3004 = 2 dans WHP R) ;
  -- WH2 et WHP R n'y arrivent pas à la même image
  local start, seen = nil, false
  local nl,nr,wl,wr,tc,tp,na,ko = 0,0,0,0,0,0,0,-1
  local pc,pp = false,false
  local right = h.J1()["P1 Right"]
  for f=A+100,A+100+N+2500 do h.at(f,function() local m=h.mem
    local stop=m:read_u8(0x10c120)
    if not start then
      if stop~=0 and (wh2 or m:read_u8(0x10b004)==2) then seen=true end
      if seen and stop==0 then start=f else return end
    end
    if f>=start+N then
      print(string.format("AIW game=%s S=%02x C=%d side=%s debut=%d base=%04x actives=%d gauche=%d droite=%d murG=%d murD=%d pieges_cpu=%d pieges_j1=%d compte=%d vies=%02x/%02x",
        wh2 and "wh2" or "whpr",S,C,SIDE,start,m:read_u16(0x100164),na,nl,nr,wl,wr,tc,tp,ko,m:read_u8(0x10600c),m:read_u8(0x10610c)))
      manager.machine:exit(); return
    end
    if SIDE=="R" then right:set_value((f-start<700 and m:read_u16(0x100002)<0xcc00) and 1 or 0) end
    local x=m:read_u16(0x100102)
    local c=(m:read_u8(0x1061d6)&0x40)~=0; local p=(m:read_u8(0x1060d6)&0x40)~=0
    if c and not pc then tc=tc+1 end; if p and not pp then tp=tp+1 end
    pc,pp=c,p
    if stop~=0 then if ko<0 and na>0 then ko=f-start end; return end
    na=na+1
    if x<0x6000 then nl=nl+1 end; if x>=0xc000 then nr=nr+1 end
    if x<=0x5400 then wl=wl+1 end; if x>=0xcc00 then wr=wr+1 end
  end) end
end

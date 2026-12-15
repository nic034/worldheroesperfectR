-- Banc graphique des décors DM. GAME = wh2 ou whp (WHP R), S = stage WHP forcé (WHP R), OUT = préfixe des fichiers de sortie.
-- Pour WH2, le stage est forcé par la ROM (rompath /tmp/w2sXX).
-- Combat : J1 va au mur gauche, puis au mur droit, en sautant ; l'ordinateur suit.
-- Relevés :
--   OUT.log : par image, écritures du registre X du sol (couche à défilement ligne à ligne) classées
--             « base » (hors interruption ligne à ligne) ou « ligne » (code de l'interruption en RAM 0x10EA80/0x2093C6) ;
--             A = écritures « ligne » à moins de 120 lignes d'une écriture de base. Indicateur de proximité, pas un écart X mesuré.
--             défaut C = sprites de décor (1-99) modifiés d'une image à l'autre alors que la caméra n'a pas bougé.
--             défaut D = grand objet de premier plan (emplacements 245-380, 12 tuiles ou plus) déplacé pendant les lignes
--             visibles : coupé en deux à l'écran (piliers, chaînes de WH2 dessinés par le moteur de WHP).
--             défaut E = objet des pièges (emplacements 82-99) déplacé pendant que le faisceau le traverse.
--   OUT_<n>.bin : VRAM complète (0x8800 mots) aux points de contrôle n = 1 (début), 2 (mur gauche), 3 (mur droit),
--             avec OUT_<n>.txt : positions des couches ($222/$22E, +4, +8 : structures de WH2 0x2097B8) au même moment.
-- TAG (WHP R) : verdict « WHPR_RESULT TAG PASS/FAIL » pour tools/mame/test_modes.py --background :
--             défauts A, D et E nuls ; pool d'objets WHP (0x107204 + curseur 0x107200) sous 100 (au-dessus, il chevaucherait les
--             personnages) ; cage 0x1C : la couche a6+8 défile d'une ligne par image (effet WH2 n° 1).
return function(h)
  if not h.aes and os.getenv("GAME") ~= "wh2" then h.coin(480); h.coin(580) end
  local g=os.getenv("GAME"); local S=tonumber(os.getenv("S") or "0",16); local OUT=assert(os.getenv("OUT"))
  local measured_floor=os.getenv("WHPR_DECOR_RASTER_DIR")~=nil
  local slowpc=tonumber(os.getenv("WHPR_RSLOW_PC") or "",16)
  local T
  if g=="wh2" then
    h.hold(700,":AUDIO_COIN","Coin 1",30); h.hold(780,":AUDIO_COIN","Coin 1",30)
    h.start1(860,10); h.start1(1000,10)
    for k=0,2 do h.p1(1050+k*30,"A",8) end
    h.p1(1300,"Right",8); h.p1(1350,"A",8)
    T=tonumber(os.getenv("T") or "1800")
  else
    for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,S) end) end
    for k=0,8 do h.start1(500+k*60,8) end
    for k=0,6 do h.p1(1100+k*40,"A",8) end
    h.p1(1520,"Right",8); h.p1(1570,"A",8)
    T=tonumber(os.getenv("T") or "2300")
  end
  local C1,C2,C3=T,T+420,T+1020
  h.p1(T+2,"Left",400); for f=T+60,T+400,90 do h.p1(f,"Up",6) end
  h.p1(T+430,"Right",580); for f=T+500,T+1000,90 do h.p1(f,"Up",6) end
  local m=h.m; local mem=h.mem
  local sg=m.devices[":spritegen"]; local vram=emu.item(sg.items["0/m_videoram"])
  local log=assert(io.open(OUT..".log","w"))
  local lineT=1/59.185/264
  local address=emu.item(sg.items["0/m_vram_offset"])
  local lastbase=nil; local defA=0; local nline=0; local nbase=0
  local nslow=0
  local rasx={}                                  -- sprites dont le X est réécrit ligne à ligne (exclus du défaut C)
  local defD=0; local defE=0
  local offscreenD=0
  local function hidden_chain(slot, oldx, newx)
    local left=math.min(oldx,newx)
    if left<0x140 then return false end
    local right=math.max(oldx,newx)
    -- Neo Geo X is nine bits. Keep chains near the wrap boundary eligible.
    for column=slot,380 do
      if column~=slot and (vram:read(0x8200+column)&0x40)==0 then break end
      right=right+((vram:read(0x8000+column)>>8)&15)+1
      if right>0x1f0 then return false end
    end
    return true
  end
  local function in_stage()
    local bank=mem:read_u8(0x105f02)
    return mem:read_u8(0x10b005)==S and mem:read_u8(0x10b004)==2
        and bank>=2 and bank<=7 and mem:read_u8(0x10c120)==0
  end
  _G.bgtap=mem:install_write_tap(0x3c0002,0x3c0003,"bg",function(_,data,mask)
    local f=h.frame()
    if f<T or f>C3 or (g~="wh2" and not in_stage()) then lastbase=nil; return end
    if mask~=0xffff then return end
    local addr=address:read(0)
    -- On MAME's NTSC model the counter is $100 at screen line 0.
    local line=(mem:read_u16(0x3c0006)>>7)-0x100
    -- défaut D : position d'un grand sprite de premier plan (245-380, tête de chaîne, 12 tuiles ou plus) changée
    -- pendant les lignes visibles : le haut et le bas de l'objet s'affichent à deux positions (objet coupé)
    local sl=addr&0x1ff
    if (addr>=0x8200+245 and addr<=0x8200+380) or (addr>=0x8400+245 and addr<=0x8400+380) then
      local s3=vram:read(0x8200+sl)
      local top=(512-(s3>>7))%512
      if line>=16 and line<240 and (s3&0x40)==0 and (s3&0x3f)>=12
          and (line-top)%512<16*(s3&0x3f) then
        local cur=vram:read(addr)
        local moved=(data>>7)~=(cur>>7)
        if addr<0x8400 and (data&0x40)~=0 then moved=false end      -- chaînée : sa position n'est pas affichée
        if moved then
          if addr>=0x8400 and hidden_chain(sl,cur>>7,data>>7) then
            offscreenD=offscreenD+1
            if offscreenD<=20 then
              log:write(string.format("D_OFFSCREEN f%d emplacement %d ligne %d X %d->%d PC %06x\n",
                f,sl,line,cur>>7,data>>7,h.cpu.state.CURPC.value))
            end
          else
            defD=defD+1
            if defD<=20 then
              log:write(string.format("D f%d emplacement %d ligne %d VRAM %04x %04x->%04x PC %06x\n",
                f,sl,line,addr,cur,data,h.cpu.state.CURPC.value))
            end
          end
        end
      end
    end
    -- défaut E : objet des pièges (emplacements 82-99, tête de chaîne) déplacé pendant que le faisceau est dans sa
    -- hauteur : coupé à l'écran pendant une image
    if (addr>=0x8200+82 and addr<=0x8200+99) or (addr>=0x8400+82 and addr<=0x8400+99) then
      local s3=vram:read(0x8200+sl)
      if (s3&0x40)==0 and (s3&0x3f)>0 then
        local top=(512-(s3>>7))%512
        local cur=vram:read(addr)
        if (data>>7)~=(cur>>7) and not (addr<0x8400 and (data&0x40)~=0) and line>=16 and line<240 and (line-top)%512<16*(s3&0x3f) then
          defE=defE+1
          if defE<=10 then
            log:write(string.format("E f%d emplacement %d ligne %d (haut %d) VRAM %04x %04x->%04x PC %06x\n",
              f,sl,line,top,addr,cur,data,h.cpu.state.CURPC.value))
          end
        end
      end
    end
    if addr<0x8400 or addr>=0x8600 then return end
    local pc=h.cpu.state["CURPC"].value
    local now=m.time:as_double()
    local isline
    if g=="wh2" then
      isline=(pc>=0x10ea00 and pc<0x10eb00) or (pc>=0x2093c6 and pc<0x2093ea)
    else
      -- Copie RAM complète (0xC0 octets) et écriture de B2_RSLOW en ROM.
      isline=(pc>=0x10ea80 and pc<0x10eb40) or ((pc==slowpc or pc==0x2f2c0) and addr==0x8432)
    end
    if isline then
      if g~="wh2" and pc==slowpc and addr==0x8432 then nslow=nslow+1 end
      nline=nline+1; rasx[addr-0x8400]=true
      if lastbase and lastbase[1]==addr and (now-lastbase[2])/lineT<120 then
        defA=defA+1; log:write(string.format("A f%d a=%04x x=%d %.0f lignes après la base\n",f,addr,data>>7,(now-lastbase[2])/lineT))
      end
    else nbase=nbase+1; lastbase={addr,now} end
  end)
  local function layers()
    local s=""
    for _,o in ipairs({0,4,8}) do s=s..string.format(" %04x/%04x",mem:read_u16(0x108222+o),mem:read_u16(0x10822e+o)) end
    return s
  end
  local function floor()                         -- couche du sol (structure a6+4) : $216 (écart de perspective), $20A, table $600
    local s=string.format("sol 216=%04x 20a=%04x 210=%04x 212=%04x 214=%04x table",mem:read_u16(0x108216+4),mem:read_u16(0x10820a+4),
      mem:read_u16(0x108210+4),mem:read_u16(0x108212+4),mem:read_u16(0x108214+4))
    for i=0,0x4f,8 do s=s..string.format(" %04x",mem:read_u16(0x108540+2*i)) end
    return s
  end
  local prev=nil; local prevpos=nil; local defC=0
  local stage_frames, cage_changes=0, 0
  local turbo = os.getenv("WHPR_DECOR_SPEED") == "turbo"
  local turbo_frames = 0
  local poolmax=0; local y8=nil; local y8n=0                                -- WHP R : curseur du pool d'objets (0x107200), base 0x107204
  local function snapshot()
    local t={}
    for s=1,99 do
      local k={vram:read(0x8000+s),vram:read(0x8200+s),rasx[s] and 0 or vram:read(0x8400+s)}
      for i=0,63 do k[#k+1]=vram:read(s*64+i) end
      t[s]=table.concat(k,",")
    end
    return t
  end
  for f=T,C3 do h.at(f,function()
    if g~="wh2" and in_stage() then
      stage_frames=stage_frames+1
      if mem:read_u8(0x105f80)==0xa5 then turbo_frames=turbo_frames+1 end
    end
    local pos=layers()..string.format(" cam %04x %04x",mem:read_u16(0x10b010),mem:read_u16(0x10b012))
    local cur=snapshot()
    if g~="wh2" then local c=mem:read_u16(0x107204)+mem:read_u16(0x107200); if c>poolmax then poolmax=c end end
    local y=mem:read_u16(0x108236)
    if y8 and y~=y8 then
      y8n=y8n+1
      if g~="wh2" and in_stage() then cage_changes=cage_changes+1 end
    end
    y8=y
    if prev and pos==prevpos then
      local ch={}
      for s=1,99 do if cur[s]~=prev[s] then ch[#ch+1]=s end end
      if #ch>0 then defC=defC+1; if defC<=40 then log:write(string.format("C f%d sprites %s (caméra immobile)\n",f,table.concat(ch," "))) end end
    end
    prev=cur; prevpos=pos
    if f==C1 or f==C2 or f==C3 then
      local n=(f==C1) and 1 or ((f==C2) and 2 or 3)
      local o=assert(io.open(OUT.."_"..n..".bin","wb"))
      for a=0,0x87ff do local w=vram:read(a); o:write(string.char((w>>8)&0xff,w&0xff)) end
      o:close()
      local p=assert(io.open(OUT.."_"..n..".txt","w")); p:write(pos.."\n"..floor().."\n"); p:close()
      m.screens[":screen"]:snapshot(OUT.."_"..n..".png")
    end
  end) end
  h.at(C3+1,function()
    log:write(string.format("RESUME base=%d ligne=%d defautA=%d defautC=%d defautD=%d defautE=%d images=%d pool<%d\n",nbase,nline,defA,defC,defD,defE,C3-T+1,poolmax))
    log:close()
    local TAG=os.getenv("TAG")
    if TAG and g~="wh2" then
      print(string.format("couverture : stage %02x, %d images de combat, %d changements en combat",S,stage_frames,cage_changes))
      local ok=stage_frames>=900 and nline>0 and (measured_floor or defA==0) and defD==0 and defE==0 and poolmax<=100 and (S~=0x1c or cage_changes>=stage_frames-60)
      if turbo then
        print(string.format("WHPR_DECOR_TURBO frames=%d active=%d", turbo_frames, stage_frames))
      end
      local speed_frames=turbo and turbo_frames or stage_frames-turbo_frames
      ok=ok and speed_frames==stage_frames
      print(string.format("WHPR_DECOR_METRICS stage=%02x speed=%s active=%d speed_frames=%d foreground=%d traps=%d offscreen=%d pool=%d raster_lines=%d cage=%d",
        S,turbo and "turbo" or "standard",stage_frames,speed_frames,defD,defE,offscreenD,poolmax,nline,cage_changes))
      print(string.format("proximité A %d, défauts D %d, E %d, D hors champ %d, pool < %d, couche a6+8 : %d changements",defA,defD,defE,offscreenD,poolmax,y8n))
      print(string.format("raster : %d lignes, %d via B2_RSLOW",nline,nslow))
      print("WHPR_RESULT "..TAG..(ok and " PASS" or " FAIL"))
    end
    m:exit()
  end)
end

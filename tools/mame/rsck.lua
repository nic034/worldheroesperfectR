-- Interruption ligne à ligne du sol (b2code.s rirq) et position de départ (B2_VBL) : contrôle et mesure en combat DM.
-- 1) Sûreté : après chaque écriture VRAM faite en interruption (sol, B2_VBL, VBL de WHP), le premier accès VRAM de la
--    boucle principale doit être une pose d'adresse, ou une écriture de donnée à l'adresse où la boucle en était
--    (adresse remise). Sinon : CORROMPU.
-- 2) Erreur de X du sol (sprite 50) : ligne par ligne, valeur en VRAM / valeur voulue (table, pointeur USP) ;
--    haut de l'image : X en VRAM à la première ligne du sol / X de départ (0x108232).
-- Variables : comme aiwall.lua (GAME, S, C, SIDE, N).
local inner=dofile("tools/mame/aiwall.lua")
return function(h)
  local cpu; local va,vm=0,1; local inirq=false; local saved=0
  local ck={addr=0,data=0,bad=0,log={}}
  local st={irq=0,bad=0,px=0,top=0,topbad=0,topmax=0,linemax=0}
  local curx=0; local want=nil; local first=true; local fr=0
  local N=tonumber(os.getenv("N") or "900")
  h.at(2600,function()
    cpu=manager.machine.devices[":maincpu"]
    if os.getenv("LAG") then local d=manager.machine.debugger
      d:command("bpset eac6,1,{printf \"L\";g}") end
  end)
  h.at(2690,function()
    _G.vt=h.mem:install_write_tap(0x3c0000,0x3c000f,"vram",function(off,data,mask)
      local ok,e=pcall(function()
      local r=off&0xe; local pc=cpu.state["CURPC"].value
      -- contexte d'interruption : masque non nul (VBL de WHP, B2_VBL, interruption du sol), sauf 0xF9E0 de la boucle
      -- principale qui écrit masque 7 depuis la ROM basse
      local m=(cpu.state["SR"].value>>8)&7
      local irq=m>=1 and (pc>=0x100000 or m<=6)
      if r==0 then
        if irq then if not inirq then saved=va; inirq=true end
        else if inirq then ck.addr=ck.addr+1; inirq=false end end
        va=data
      elseif r==4 then vm=data
      elseif r==2 then
        if va==0x8432 then curx=data end
        if not irq and inirq and fr<2700 then inirq=false end    -- état initial du relevé inconnu
        if not irq and inirq then
          if va==saved then ck.data=ck.data+1 else ck.bad=ck.bad+1
            if #ck.log<20 then ck.log[#ck.log+1]=string.format("f%d pc=%06x va=%04x attendu=%04x",fr,pc,va,saved) end end
          inirq=false
        end
        va=(va+vm)&0xffff
      elseif r==0xc and pc==0x10ea80 then
        local v=h.mem:read_u16(0x3c0006)>>7
        if v>=0x110 and v<0x1f0 and fr>=2700 then
          if first then
            local d=math.abs((curx>>7)-(h.mem:read_u16(0x108232)>>7)); d=math.min(d,512-d)
            st.top=st.top+1; if d>2 then st.topbad=st.topbad+1 end; if d>st.topmax then st.topmax=d end
          elseif want then
            local d=math.abs((curx>>7)-(want>>7)); d=math.min(d,512-d)
            st.irq=st.irq+1; if d>2 then st.bad=st.bad+1; st.px=st.px+d end; if d>st.linemax then st.linemax=d end
            if d>8 then st.fb=st.fb or {}; st.fb[fr]=true end
            if os.getenv("DBG") and d>20 and #ck.log<40 then ck.log[#ck.log+1]=string.format("L f%d v%d x=%04x voulu=%04x pc=%06x",fr,v,curx,want,h.mem:read_u32(cpu.state["SP"].value+2)) end
          end
          first=false
        end
        want=h.mem:read_u16(cpu.state["USP"].value)
      elseif r==0xc then first=true; want=nil end
      end) if not ok and not _G.pe then _G.pe=1 print("ERR",e) end
    end) end)
  for f=2700,2600+N do h.at(f,function() fr=f end) end
  inner(h)
  h.at(2600+N-4,function()
    print(string.format("RSCK S=%s surete: adresse=%d donnee=%d CORROMPU=%d | haut faux %d/%d max %dpx | lignes fausses %d/%d (%d px) max %dpx",
      os.getenv("S"),ck.addr,ck.data,ck.bad,st.topbad,st.top,st.topmax,st.bad,st.irq,st.px,st.linemax))
    local nf=0 for _ in pairs(st.fb or {}) do nf=nf+1 end
    print(string.format("  images avec une ligne du sol fausse de plus de 8 px : %d",nf))
    for _,l in ipairs(ck.log) do print("  "..l) end
    if os.getenv("LAG") then local n=0 for _,l in ipairs(manager.machine.debugger.consolelog) do if l=="L" then n=n+1 end end
      print(string.format("  boucles principales %d pour %d images (images perdues %d)",n,N,N-n)) end
  end)
end

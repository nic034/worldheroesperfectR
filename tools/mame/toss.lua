-- Banc du tirage au sort du MODE SELECT à deux joueurs (WH2 d'origine ou WHP R, tous deux sur AES).
--
-- Variables d'environnement :
--   GAME   = wh2 | whp        (wh2 : code d'origine en 0x4220A ; whp : code relogé en 0x24220A, banque 1)
--   CASE   = toss | both_dm   (toss : J1 DEATH MATCH, J2 NORMAL GAME -> tirage ; both_dm : les deux en DEATH MATCH)
--   D      = décalage (images) de la validation du joueur 2 : fait varier l'instant du tirage
--   OUT    = fichier CSV : une ligne par image depuis l'entrée du sélecteur
--   SNAP   = dossier facultatif : une capture toutes les 2 images pendant la fenêtre observée
--   TAG    = nom du scénario pour la ligne WHPR_RESULT
--
-- Le sélecteur est repéré comme dans w6.lua : écriture de 0x10E204 depuis le début de la routine MODE SELECT.
-- Toutes les entrées du sélecteur sont placées relativement à cette image, pour que WH2 et WHP R reçoivent
-- la même séquence. Le résultat de WH2 est lu dans $4131(a6) = 0x10C131 (copié par ms_exit dans 0x105F00),
-- le choix par joueur dans $4555(a6) = 0x10C555.
return function(h)
  local game = os.getenv("GAME") or "whp"
  local case = os.getenv("CASE") or "toss"
  local delay = tonumber(os.getenv("D") or "0")
  local tag = os.getenv("TAG") or ("toss_" .. game .. "_" .. case)
  local out = os.getenv("OUT")
  local snapdir = os.getenv("SNAP")
  local entry_pc = game == "wh2" and 0x4220a or 0x24220a
  local WINDOW = 900
  local mem = h.mem
  local entry, exit_frame, combat_bank, dmflag_exit
  local rows = {}
  local errors = {}
  local function expect(v, msg) if not v then errors[#errors + 1] = msg end end

  -- Avant le sélecteur : crédit et départ des deux joueurs, puis A répété jusqu'à l'entrée (choix des personnages).
  for k = 0, 8 do h.start1(500 + k * 60, 8) end
  h.start2(1000, 8); h.start2(1060, 8)
  for k = 0, 40 do
    local f = 1100 + k * 40
    h.at(f, function() if not entry then h.p1(f + 1, "A", 8) end end)
    h.at(f + 20, function() if not entry then h.p2(f + 21, "A", 8) end end)
  end

  -- Dans le sélecteur : J1 vers DEATH MATCH puis A ; J2 reste sur NORMAL (toss) ou va aussi sur DEATH MATCH.
  local function schedule(e)
    h.p1(e + 60, "Right", 8); h.p1(e + 100, "A", 8)
    if case == "both_dm" then h.p2(e + 70, "Right", 8) end
    h.p2(e + 120 + delay, "A", 8)
  end

  local vram
  local function fnv(acc, v) return ((acc ~ v) * 16777619) & 0xffffffff end
  local function hash_vram(first, last)
    local a = 2166136261
    for addr = first, last do a = fnv(a, vram:read(addr)) end
    return a
  end
  local function hash_mem(first, last)
    local a = 2166136261
    for addr = first, last, 2 do a = fnv(a, mem:read_u16(addr)) end
    return a
  end

  h.at(5, function()
    vram = emu.item(assert(h.m.devices[":spritegen"].items["0/m_videoram"], "VRAM LSPC indisponible"))
    _G.toss_entry = mem:install_write_tap(0x10e204, 0x10e205, "toss_entry", function()
      if not entry and h.cpu.state["CURPC"].value == entry_pc then
        entry = h.frame()
        print(string.format("ENTREE f%d", entry))
        schedule(entry)
      end
    end)
    if game == "whp" then
      _G.toss_bank = mem:install_write_tap(0x2ffff0, 0x2ffff1, "toss_bank", function(off, data, mask)
        if not entry or mask ~= 0xffff then return end
        if data == 0 and not exit_frame then
          exit_frame = h.frame()
        elseif data >= 2 and data <= 7 and exit_frame and not combat_bank then
          combat_bank = data
          dmflag_exit = mem:read_u8(0x105f00)
        end
      end)
    end
  end)

  emu.register_frame_done(function()
    if not entry or not vram then return end
    local rel = h.frame() - entry
    if rel < 0 or rel > WINDOW then return end
    rows[#rows + 1] = string.format("%d,%08x,%08x,%08x,%02x,%02x,%d", rel,
      hash_vram(0x7000, 0x74ff),            -- couche FIX (texte, cadre, curseurs éventuels)
      hash_vram(0x8000, 0x85ff),            -- SCB2-SCB4 : réduction, Y/hauteur, X des sprites
      hash_mem(0x400000, 0x401ffe),         -- palettes (surbrillance par cycle de couleurs éventuelle)
      mem:read_u8(0x10c131), mem:read_u8(0x10c555), exit_frame and 1 or 0)
    if snapdir and rel % 2 == 0 then
      h.m.screens[":screen"]:snapshot(string.format("%s/%s_%04d.png", snapdir, tag, rel))
    end
  end)

  local stop = game == "whp" and 4200 or 3400
  h.at(stop - 1, function()
    if out then
      local f = assert(io.open(out, "w"))
      f:write("rel,fix,spr,pal,m4131,m4555,sorti\n")
      for _, r in ipairs(rows) do f:write(r, "\n") end
      f:close()
    end
    expect(entry, "sélecteur jamais ouvert")
    if entry then
      -- Le dernier état de $4131 dans la fenêtre est le mode tiré (ou choisi).
      local last = rows[#rows]
      print(string.format("FENETRE %d images, dernier $4131=%s $4555=%s", #rows,
        last and last:match("^[^,]*,[^,]*,[^,]*,[^,]*,(%x+)") or "?",
        last and last:match(",(%x+),%d$") or "?"))
    end
    if game == "whp" then
      print(string.format("SORTIE f%s DMFLAG=%s COMBAT banque=%s", tostring(exit_frame),
        tostring(dmflag_exit), tostring(combat_bank)))
      expect(exit_frame, "retour en banque 0 absent")
      if case == "both_dm" then
        expect(dmflag_exit == 1, "les deux joueurs ont choisi DEATH MATCH mais le mode validé n'est pas DM")
        expect(combat_bank, "combat Deathmatch non lancé (aucune banque de stage 2-7)")
      else
        -- Après un tirage, le combat doit suivre le mode tiré : banque DM si et seulement si DMFLAG = 1.
        local dm = mem:read_u8(0x105f00)
        expect(dm == 0 or dm == 1, "DMFLAG hors de 0/1")
        expect((dm == 1) == (combat_bank ~= nil), "combat incohérent avec le mode tiré")
      end
    end
    for _, e in ipairs(errors) do print("ECHEC " .. e) end
    print("WHPR_RESULT " .. tag .. " " .. (#errors == 0 and "PASS" or "FAIL"))
  end)
  h.exit(stop)
end

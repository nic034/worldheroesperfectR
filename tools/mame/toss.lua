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
  if not h.aes and os.getenv("GAME") ~= "wh2" then h.coin(480); h.coin(580) end
  local game = os.getenv("GAME") or "whp"
  local case = os.getenv("CASE") or "toss"
  local delay = tonumber(os.getenv("D") or "0")
  local tag = os.getenv("TAG") or ("toss_" .. game .. "_" .. case)
  local out = os.getenv("OUT")
  local snapdir = os.getenv("SNAP")
  local reference = game == "wh2"
  local code_base = reference and 0 or 0x200000
  local entry_pc = code_base + 0x4220a
  local WINDOW = 900
  local mem = h.mem
  local entry, exit_frame, players, selected_mode, choices, dmflag_exit, choice_exit
  local intro, combat, combat_bank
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

  h.at(h.aes and 5 or 400, function()
    local index = assert(h.m.devices[":spritegen"].items["0/m_videoram"], "VRAM LSPC indisponible")
    vram = emu.item(index)
    _G.toss_entry = mem:install_write_tap(0x10e204, 0x10e205, "toss_entry", function()
      if not entry and (h.cpu.state["CURPC"].value & 0xffffff) == entry_pc then
        entry = h.frame()
        players = mem:read_u8(0x10b408)
        print(string.format("ENTREE f%d", entry))
        schedule(entry)
      end
    end)
    _G.toss_mode = mem:install_write_tap(0x10c130, 0x10c131, "toss_mode", function(_, data, mask)
      if not entry or exit_frame or mask & 0x00ff == 0 then return end
      local pc = (h.cpu.state["CURPC"].value & 0xffffff) - code_base
      if pc == 0x42a8a or pc == 0x42b38 then
        selected_mode = data & 0xff
        choices = mem:read_u8(0x10c555)
        print(string.format("CHOIX f%d mode=%d joueurs=%02x", h.frame(), selected_mode, choices))
      end
    end)
    if reference then
      _G.toss_return = mem:install_write_tap(0x10b004, 0x10b005, "toss_return", function()
        if selected_mode and not exit_frame and (h.cpu.state["CURPC"].value & 0xffffff) == 0xadbc then
          exit_frame = h.frame()
          dmflag_exit, choice_exit = selected_mode, choices
        end
      end)
    else
      _G.toss_return = mem:install_write_tap(0x2ffff0, 0x2ffff1, "toss_return", function(_, data, mask)
        if not entry or exit_frame or mask ~= 0xffff or data ~= 0 then return end
        local pc = h.cpu.state["CURPC"].value & 0xffffff
        if pc >= 0x4d76c and pc < 0x4d7a6 then
          exit_frame = h.frame()
          dmflag_exit = mem:read_u8(0x105f00)
          choice_exit = mem:read_u8(0x105f01)
        end
      end)
    end
  end)

  emu.register_frame_done(function()
    if exit_frame and not combat and mem:read_u8(0x10b408) == 3 then
      local phase = mem:read_u8(0x10b004)
      local lock = mem:read_u8(0x10c120)
      local timer = mem:read_u8(0x10c109)
      if not reference and dmflag_exit == 1 then timer = mem:read_u16(0x105f04) end
      -- WH2 encode aussi le stage dans $3004. Dans WHP, 2 est la phase de combat.
      if (reference or phase == 2) and lock ~= 0 then intro = true end
      if intro and lock == 0 and timer ~= 0 and (reference or phase == 2) then
        combat = h.frame()
        combat_bank = not reference and mem:read_u8(0x105f02) or nil
      end
    end
    if not entry or not vram or not (out or snapdir) then return end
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

  local stop = reference and 3400 or 4200
  h.at(stop - 1, function()
    if out then
      local f = assert(io.open(out, "w"))
      f:write("rel,fix,spr,pal,m4131,m4555,sorti\n")
      for _, r in ipairs(rows) do f:write(r, "\n") end
      f:close()
    end
    print(string.format("SORTIE f%s DMFLAG=%s COMBAT f%s banque=%s", tostring(exit_frame),
      tostring(dmflag_exit), tostring(combat), tostring(combat_bank)))
    expect(players == 3, "sélecteur à deux joueurs jamais ouvert")
    expect(exit_frame, "sortie du sélecteur absente")
    expect(dmflag_exit == 0 or dmflag_exit == 1, "mode validé hors de 0/1")
    expect(selected_mode == dmflag_exit, "mode différent de la décision du sélecteur")
    local expected_choices = case == "both_dm" and 3 or 1
    expect(choices == expected_choices and choice_exit == expected_choices, "choix des joueurs inattendus")
    if case == "both_dm" then
      expect(dmflag_exit == 1, "accord sur DEATH MATCH non respecté")
    end
    expect(combat, "premier combat à deux joueurs absent")
    if not reference and combat then
      local wanted = dmflag_exit == 1 and combat_bank >= 2 and combat_bank <= 7
        or dmflag_exit == 0 and combat_bank == 0
      expect(wanted, "banque de combat incohérente avec le mode validé")
    end
    for _, e in ipairs(errors) do print("ECHEC " .. e) end
    print("WHPR_RESULT " .. tag .. " " .. (#errors == 0 and "PASS" or "FAIL"))
  end)
  h.exit(stop)
end

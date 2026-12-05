-- Séries de victoires du Deathmatch à 2 joueurs (WH2 $6069) : choix du stage et mise à jour après un K.-O.
-- WHPR_SERIES_CASE :
--   stage_2p         aucune série : stage du personnage du joueur 2 (WH2 0xAD92)
--   stage_2p_series  le joueur 2 a une série : stage du personnage du joueur 1
--   series_update    le joueur 1 est K.-O. (vie 0xFF), le compte se termine : série du joueur 2 = 1, celle du joueur 1 = 0
return function(h)
  if not h.aes and os.getenv("GAME") ~= "wh2" then h.coin(480); h.coin(580) end
  local name = assert(os.getenv("WHPR_SERIES_CASE"))
  local mem = h.mem
  local STRK1, STRK2 = 0x105f4f, 0x105f6f
  -- stage DM retenu pour chaque personnage 0-13 (table générée depuis WH2, identifiants de stage WHP)
  local stage_of = {0x1a,0x19,0x15,0x16,0x1b,0x17,0x18,0x19,0x18,0x1a,0x1b,0x16,0x1c,0x15}
  local errors, checked = {}, false
  local function expect(ok, detail) if not ok then errors[#errors + 1] = detail end end

  for k=0,8 do h.start1(500+k*60,8) end
  h.start2(1000,8); h.start2(1060,8)
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  for k=0,6 do h.p2(1120+k*40,"A",8) end
  h.p1(1700,"Right",8); h.p1(1750,"A",8); h.p2(1710,"Right",8); h.p2(1760,"A",8)
  if name == "stage_2p_series" then
    for f=1000,1900,5 do h.at(f, function() mem:write_u8(STRK2, 2) end) end
  end

  local c1, c2
  h.at(2500, function()
    c1, c2 = mem:read_u8(0x106004) - 1, mem:read_u8(0x106104) - 1
    local stage = mem:read_u8(0x10b005)
    print(string.format("SERIES f2500 c1=%d c2=%d stage=%02x players=%02x dm=%02x strk=%02x/%02x",
      c1, c2, stage, mem:read_u8(0x10b408), mem:read_u8(0x105f00), mem:read_u8(STRK1), mem:read_u8(STRK2)))
    expect(mem:read_u8(0x10b408) == 3 and mem:read_u8(0x105f00) == 1, "combat Deathmatch à deux joueurs non atteint")
    expect(c1 >= 0 and c1 < 14 and c2 >= 0 and c2 < 14, "personnages hors des 14 de WH2")
    if c1 >= 0 and c1 < 14 and c2 >= 0 and c2 < 14 then
      expect(stage_of[c1 + 1] ~= stage_of[c2 + 1], "personnages au stage identique : essai non discriminant")
      local wanted = (name == "stage_2p_series") and stage_of[c1 + 1] or stage_of[c2 + 1]
      expect(stage == wanted, string.format("stage %02x au lieu de %02x", stage, wanted))
    end
  end)

  if name == "series_update" then
    h.at(2700, function() mem:write_u8(0x10600c, 0xff) end)
    h.at(4100, function()
      local s1, s2 = mem:read_u8(STRK1), mem:read_u8(STRK2)
      print(string.format("SERIES f4100 4130=%02x strk=%02x/%02x", mem:read_u8(0x10c130), s1, s2))
      expect(mem:read_u8(0x10c130) == 1, "joueur 1 non désigné perdant")
      expect(s1 == 0 and s2 == 1, string.format("séries %02x/%02x au lieu de 00/01", s1, s2))
    end)
  end

  local last = name == "series_update" and 4150 or 2550
  h.at(last, function()
    for _, detail in ipairs(errors) do print("ECHEC " .. detail) end
    print("WHPR_RESULT " .. name .. " " .. (#errors == 0 and "PASS" or "FAIL"))
    h.m:exit()
  end)
end

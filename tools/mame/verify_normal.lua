-- Premier round NORMAL à deux joueurs, jusqu'au résultat au temps écoulé.
-- WHPR_REFERENCE=1 permet d'étalonner le scénario sur le WHP d'origine sous AES.
return function(h)
  local reference = os.getenv("WHPR_REFERENCE") == "1"
  local name = reference and "normal_reference" or "normal_match"
  local mem = h.mem
  local selector, selector_tap
  local intro, started, ticked, expired, damage, wrong_mode
  local limit = 7600
  local sprite_output = os.getenv('WHPR_SPRITES_OUT')
  local sprites = sprite_output and dofile(assert(os.getenv('WHPR_SPRITES_SCRIPT')))(h, sprite_output)

  if not h.aes then h.coin(480); h.coin(580) end
  for k = 0, 8 do h.start1(500 + k * 60, 8) end
  h.start2(1000, 8)
  h.start2(1060, 8)
  for k = 0, 12 do
    local f = 1100 + k * 40
    h.at(f, function() if not selector then h.p1(f + 1, "A", 8) end end)
    h.at(f + 20, function() if not selector then h.p2(f + 21, "A", 8) end end)
  end

  if not reference then
    h.at(5, function()
      selector_tap = mem:install_write_tap(0x10e204, 0x10e205, "whpr_normal_entry", function()
        if selector or (h.cpu.state["CURPC"].value & 0xffffff) ~= 0x24220a then return end
        selector = h.frame()
        h.p1(selector + 100, "A", 8)
        h.p2(selector + 120, "A", 8)
      end)
    end)
  end

  local function report(loser)
    if sprites then sprites.finish() end
    local errors = {}
    local function expect(ok, message) if not ok then errors[#errors + 1] = message end end
    expect(reference or (selector_tap and selector), "sélecteur NORMAL jamais ouvert")
    expect(started, "premier round à deux joueurs absent")
    expect(not wrong_mode, "Deathmatch actif pendant le round NORMAL")
    expect(damage, "aucun impact sur le joueur 2")
    expect(ticked and expired, "minuterie 99, 98 puis 00 non observée")
    expect(loser == 2, "joueur 2 non déclaré perdant au temps écoulé")
    for _, message in ipairs(errors) do print("ECHEC " .. message) end
    print("WHPR_RESULT " .. name .. " " .. (#errors == 0 and "PASS" or "FAIL"))
    h.m:exit()
  end

  emu.register_frame_done(function()
    local f = h.frame()
    if f >= limit then report() return end
    if f < 1100 or (not reference and not selector) then return end
    if mem:read_u8(0x10b408) ~= 3 or mem:read_u8(0x10b004) ~= 2 then return end
    local lock = mem:read_u8(0x10c120)
    local timer = mem:read_u8(0x10c109)
    local life1 = mem:read_u8(0x10600c)
    local life2 = mem:read_u8(0x10610c)
    if sprites then sprites.frame((expired or (started and timer == 0)) and 'resultat' or started and 'combat' or 'intro') end
    if not started then
      if lock ~= 0 then intro = true end
      if not intro or lock ~= 0 or timer ~= 0x99 or life1 ~= 0xc0 or life2 ~= 0xc0 then return end
      started = f
      print(string.format("NORMAL début f%d minuterie=%02x vies=%02x/%02x", f, timer, life1, life2))
      h.p1(f + 2, "Right", 110)
      for attack = f + 115, f + 260, 13 do h.p1(attack, "A", 4) end
    end
    if not reference and (mem:read_u8(0x105f00) ~= 0 or mem:read_u8(0x105f02) ~= 0) then
      wrong_mode = true
    end
    if timer == 0x98 then ticked = true end
    if not damage and lock == 0 and life1 == 0xc0 and life2 > 0 and life2 < 0xc0 then
      damage = f
      print(string.format("NORMAL impact f%d vies=%02x/%02x", f, life1, life2))
    end
    if ticked and not expired and timer == 0 and lock ~= 0 then
      expired = f
      print(string.format("NORMAL temps écoulé f%d vies=%02x/%02x", f, life1, life2))
    end
    local loser = mem:read_u8(0x10c130)
    if expired and loser ~= 0 then
      print(string.format("NORMAL résultat f%d perdant=%d", f, loser))
      report(loser)
    end
  end)
end

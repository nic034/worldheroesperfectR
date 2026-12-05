-- Observe les transitions réelles du sélecteur en rejouant un scénario existant.
return function(h)
  local name = assert(os.getenv("WHPR_MODE_CASE"))
  local play = dofile(assert(os.getenv("WHPR_SCENARIO")))
  local mem = h.mem
  local sessions = {}
  local active
  local bank_tap, result_tap, timer_tap

  local function pc()
    return h.cpu.state["CURPC"].value
  end

  -- Sur MVS, installer les taps après la configuration des banques par le BIOS.
  h.at(h.aes and 5 or 400, function()
    bank_tap = mem:install_write_tap(0x2ffff0, 0x2ffff1, "whpr_bank", function(offset, data, mask)
      local address = pc()
      if address < 0x4d76c or address >= 0x4d7a6 or mask ~= 0xffff then return end
      if data == 1 then
        active = {opened = h.frame(), players_in = mem:read_u8(0x10b408)}
        sessions[#sessions + 1] = active
      elseif data == 0 and active then
        active.closed = h.frame()
        active.players_out = mem:read_u8(0x10b408)
        active.mode = mem:read_u8(0x105f00)
        active.choice = mem:read_u8(0x105f01)
        active = nil
      end
    end)
    result_tap = mem:install_write_tap(0x105f00, 0x105f01, "whpr_result", function(offset, data, mask)
      if active and pc() >= 0x231000 and pc() < 0x240000 then
        if mask & 0xff00 ~= 0 then active.wrote_mode = true end
        if mask & 0x00ff ~= 0 then active.wrote_choice = true end
      end
    end)
    timer_tap = mem:install_write_tap(0x10c22c, 0x10c22d, "whpr_timer", function(offset, data, mask)
      if active and mask == 0xffff and (pc() < 0x231000 or pc() >= 0x240000) then
        if data > 0 then active.timer_ran = true end
        if data == 0 and active.timer_ran then active.timer_elapsed = true end
      end
    end)
  end)

  local function report()
    -- Les objets des taps restent référencés jusqu'à la fin du scénario.
    local installed = bank_tap and result_tap and timer_tap
    local errors = {}
    local function expect(value, detail)
      if not value then errors[#errors + 1] = detail end
    end
    for i, session in ipairs(sessions) do
      print(string.format("MODE %d entrée=%d sortie=%s joueurs=%d/%s résultat=%s choix=%s délai=%s",
        i, session.opened, tostring(session.closed), session.players_in, tostring(session.players_out),
        tostring(session.mode), tostring(session.choice), tostring(session.timer_elapsed == true)))
    end
    expect(installed, "observateurs absents")
    local first = sessions[1]
    expect(first, "sélecteur jamais ouvert")
    if first then
      expect(first.closed, "retour en banque 0 absent")
      expect(first.wrote_mode and first.wrote_choice, "résultat incomplet en RAM")
      expect(first.mode == 0 or first.mode == 1, "mode hors de 0/1")
      if name == "join" then
        expect(first.players_in == 1 and first.players_out == 3, "arrivée du joueur 2 non observée")
        local again = sessions[2]
        expect(again and again.players_in == 3, "sélecteur non relancé après le retour au choix des personnages")
      else
        expect(#sessions == 1, "nombre de passages inattendu")
        local players = name == "two_players" and 3 or 1
        expect(first.players_in == players and first.players_out == players, "joueurs actifs inattendus")
        if name ~= "two_players" then
          local expected_mode = name == "deathmatch" and 1 or 0
          expect(first.mode == expected_mode, "mauvais mode validé")
        end
        if name == "timeout" then
          expect(first.timer_elapsed, "expiration de la minuterie non observée")
        end
      end
    end
    for _, detail in ipairs(errors) do print("ECHEC " .. detail) end
    print("WHPR_RESULT " .. name .. " " .. (#errors == 0 and "PASS" or "FAIL"))
  end

  local exit = h.exit
  h.exit = function(frame)
    h.at(frame, report)
    exit(frame)
  end
  h.snap = function() end
  play(h)
end

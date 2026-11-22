-- Mesure la transaction de dégâts dans trap_hit sur le premier combat du scénario.
return function(h, in_fight)
  local mem = h.mem
  local damage = 0x0a
  local reactions = {[0x990] = 0xff20, [0x991] = 0, [0x992] = 0, [0x993] = 0xff10}
  local players = {0x106000, 0x106100}
  local taps = {}
  local errors = {}
  local victim_id
  local hit
  local transfers = 0

  local function problem(message)
    errors[#errors + 1] = string.format("piège f%d : %s", h.frame(), message)
  end

  local function begin(amount)
    if hit then problem("coup de piège précédent non terminé") end
    local player = victim_id
    victim_id = nil
    hit = nil
    if not player then
      problem("ordre de dégâts sans écriture de l'attaque joueur")
      return
    end

    local victim = players[player]
    local opponent = players[3 - player]
    local attack = mem:read_u16(victim + 0x50)
    local reaction = mem:read_u16(victim + 0x44)
    local kind = mem:read_u8(victim + 0x46)
    local flag = mem:read_u8(victim + 0xd6)
    if amount ~= damage then problem(string.format("ordre de dégâts %02x au lieu de %02x", amount, damage)) end
    if not reactions[attack] then
      problem(string.format("attaque hors plage : %04x", attack))
    elseif reaction ~= reactions[attack] or kind ~= 3 or flag & 0x40 == 0 then
      problem(string.format("réaction inattendue pour %04x : %04x, type=%02x, drapeaux=%02x", attack, reaction, kind, flag))
    end
    hit = {
      player = player, attack = attack, victim = victim, opponent = opponent, cleared = false,
      before_victim = mem:read_u8(victim + 0x0c), before_opponent = mem:read_u8(opponent + 0x0c),
    }
  end

  local function clear()
    if not hit then return end
    if not hit.cleared then
      -- B2_DMG consomme TRAPDMG avant les écritures des vies.
      hit.cleared = true
      return
    end
    -- trap_hit remet TRAPDMG à zéro après le retour du moteur de dégâts.
    local victim = mem:read_u8(hit.victim + 0x0c)
    local opponent = mem:read_u8(hit.opponent + 0x0c)
    print(string.format("TRAP f%d J%d attaque=%04x vie=%02x>%02x adversaire=%02x>%02x",
      h.frame(), hit.player, hit.attack, hit.before_victim, victim, hit.before_opponent, opponent))
    -- Mesurer le transfert sur un coup ordinaire, hors K.-O. et saturation.
    if hit.before_victim > damage and hit.before_victim < 0xff and hit.before_opponent + damage < 0xee then
      if victim == hit.before_victim - damage and opponent == hit.before_opponent + damage then
        transfers = transfers + 1
      else
        problem("le transfert de vie attendu (−10/+10) n'a pas eu lieu")
      end
    end
    hit = nil
  end

  h.at(5, function()
    for player, base in ipairs(players) do
      taps[player] = mem:install_write_tap(base + 0x50, base + 0x51, "whpr_trap_attack_" .. player,
        function(offset, data, mask)
          local pc = h.cpu.state["CURPC"].value
          if in_fight() and pc >= 0x2f8800 and pc < 0x2fa000 and mask == 0xffff then
            if victim_id then problem("attaque de piège précédente sans ordre de dégâts") end
            victim_id = player
          end
        end)
    end
    taps.damage = mem:install_write_tap(0x105f08, 0x105f09, "whpr_trap_damage",
      function(offset, data, mask)
        local pc = h.cpu.state["CURPC"].value
        if not in_fight() or pc < 0x2f8800 or pc >= 0x2fa000 or mask & 0xff == 0 then return end
        local amount = data & 0xff
        if amount == 0 then
          clear()
        else
          begin(amount)
        end
      end)
  end)

  return function(expect)
    expect(taps[1] and taps[2] and taps.damage, "observateurs des pièges absents")
    for _, detail in ipairs(errors) do expect(false, detail) end
    expect(not victim_id, "attaque de piège sans ordre de dégâts")
    expect(not hit, "coup de piège non terminé")
    expect(transfers > 0, "aucun transfert de vie mesuré sur un coup de piège hors K.-O.")
  end
end

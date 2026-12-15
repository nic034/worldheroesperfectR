-- Vérifie les dégâts de trap_hit et l'état de réaction choisi par WHP.
return function(h, in_fight)
  local mem = h.mem
  local base_damage = 0x0a
  local reactions = {[0x990] = 0xff20, [0x991] = 0, [0x992] = 0, [0x993] = 0xff10}
  local states = {
    [0x990] = {ground = 0xb3, air = 0xb7},   -- projection de WH2 (pointes)
    [0x991] = {ground = 0xc8, air = 0xc9},   -- flamme de WH2 (stades à explosions)
    [0x992] = {ground = 0xce, air = 0xcf},   -- électrocution de WH2 (stade à éclair)
    [0x993] = {ground = 0xb3, air = 0xb7},   -- projection de WH2 (scie)
  }
  local players = {0x106000, 0x106100}
  local taps = {}
  local errors = {}
  local victim_id
  local hit
  local transfers = 0
  local resolved = 0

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
    local x = mem:read_u16(victim - 0x6000 + 2)
    if x >= 0xf800 then problem(string.format("cible hors limite X : %04x", x)) end
    local attack = mem:read_u16(victim + 0x50)
    local reaction = mem:read_u16(victim + 0x44)
    local kind = mem:read_u8(victim + 0x46)
    local flag = mem:read_u8(victim + 0xd6)
    if amount ~= base_damage then problem(string.format("base %02x au lieu de %02x", amount, base_damage)) end
    if not reactions[attack] then
      problem(string.format("attaque hors plage : %04x", attack))
    elseif reaction ~= reactions[attack] or kind ~= 3 or flag & 0x40 == 0 then
      problem(string.format("réaction inattendue pour %04x : %04x, type=%02x, drapeaux=%02x", attack, reaction, kind, flag))
    end
    local life = mem:read_u8(victim + 0x0c)
    local tail_blocked = mem:read_u8(0x10c120) ~= 0 or mem:read_u8(0x10b0c9) ~= 0 or life == 0xff
    local damage = base_damage
    if tail_blocked or mem:read_u8(0x10c10a) ~= 0 then
      damage = 0
    elseif flag & 0x80 ~= 0 then
      damage = math.min(4, math.max(1, (life + 28) // 29))
    elseif mem:read_u8(opponent + 0xe3) & 0x20 ~= 0 then
      damage = 6
    end
    hit = {
      player = player, attack = attack, victim = victim, opponent = opponent, cleared = false,
      before_victim = life, before_opponent = mem:read_u8(opponent + 0x0c),
      damage = damage, tail_blocked = tail_blocked,
    }
  end

  local function clear()
    if not hit then return end
    if not hit.cleared and not hit.tail_blocked then
      -- B2_DMG consomme TRAPDMG avant les écritures des vies.
      hit.cleared = true
      return
    end
    -- trap_hit remet TRAPDMG à zéro après le retour du moteur de dégâts.
    local victim = mem:read_u8(hit.victim + 0x0c)
    local opponent = mem:read_u8(hit.opponent + 0x0c)
    local damage = hit.damage
    print(string.format("TRAP f%d J%d attaque=%04x attendu=%d vie=%02x>%02x adversaire=%02x>%02x",
      h.frame(), hit.player, hit.attack, damage, hit.before_victim, victim, hit.before_opponent, opponent))
    -- Mesurer le transfert sur un coup ordinaire, hors K.-O. et saturation.
    if damage == 0 then
      if victim ~= hit.before_victim or opponent ~= hit.before_opponent then
        problem("les vies ont changé malgré la protection du combat")
      end
    elseif hit.before_victim >= damage and hit.before_opponent + damage < 0xee then
      if victim == hit.before_victim - damage and opponent == hit.before_opponent + damage then
        transfers = transfers + 1
      else
        problem(string.format("le transfert de vie attendu (−%d/+%d) n'a pas eu lieu", damage, damage))
      end
    end
    hit = nil
  end

  local function check_state(victim, player, state)
    local attack = mem:read_u16(victim + 0x50)
    local expected = states[attack]
    if not expected then return end
    local air = mem:read_u16(victim - 0x6000) > mem:read_u16(0x10c102)
    local target = air and expected.air or expected.ground
    if target == 0xae and mem:read_u8(victim + 0xa13) ~= 0 then target = 0xaf end
    print(string.format("TRAP_STATE f%d J%d attaque=%04x air=%s état=%04x",
      h.frame(), player, attack, tostring(air), state))
    if state == target then
      resolved = resolved + 1
    else
      problem(string.format("état %04x au lieu de %04x pour %04x", state, target, attack))
    end
  end

  local function check_wall_motion(object, player)
    if mem:read_u16(object + 0x6050) ~= 0x990 then return end
    if mem:read_u16(object + 0x60da) - mem:read_u16(object + 0x64) ~= 0xa8 then return end
    if mem:read_u8(object + 0x60dc) ~= 1 then return end
    local wall = mem:read_u8(object + 0x605a)
    local dx = mem:read_u16(object + 0x0e)
    if wall & 0x80 == 0 or dx == 0 then return end
    if (wall & 1 ~= 0) ~= (dx < 0x8000) then
      problem(string.format("J%d repoussé vers le mur, côté=%02x vitesse=%04x", player, wall, dx))
    end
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
      local object = base - 0x6000
      local state_addr = object + 0x66
      taps["state" .. player] = mem:install_write_tap(state_addr, state_addr + 1, "whpr_trap_state_" .. player,
        function(offset, data, mask)
          local pc = h.cpu.state["CURPC"].value
          -- Écriture de l'état pour une victime hors K.-O. (routage WHP 0x2DAD6).
          if in_fight() and pc == 0x2db90 and mask == 0xffff then
            check_state(base, player, data)
          end
        end)
      taps["wall" .. player] = mem:install_write_tap(object + 2, object + 3, "whpr_trap_wall_" .. player,
        function(offset, data, mask)
          if in_fight() and h.native_x_write(h.cpu.state["CURPC"].value) and mask == 0xffff then
            check_wall_motion(object, player)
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
    expect(taps[1] and taps[2] and taps.damage and taps.state1 and taps.state2
      and taps.wall1 and taps.wall2, "observateurs des pièges absents")
    for _, detail in ipairs(errors) do expect(false, detail) end
    expect(not victim_id, "attaque de piège sans ordre de dégâts")
    expect(not hit, "coup de piège non terminé")
    expect(transfers > 0, "aucun transfert de vie mesuré sur un coup de piège hors K.-O.")
    expect(resolved > 0, "aucun état de réaction de piège mesuré hors K.-O.")
  end
end

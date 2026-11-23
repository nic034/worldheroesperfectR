-- Vérifie le premier combat après le forçage prévu par B2_STAGE.
return function(h)
  local name = assert(os.getenv("WHPR_STAGE_CASE"))
  local stage = assert(tonumber(os.getenv("S"), 16))
  local expected_bank = assert(tonumber(os.getenv("WHPR_STAGE_BANK")))
  local play = dofile(assert(os.getenv("WHPR_SCENARIO")))
  local mem = h.mem
  local bank_tap, active_tap, timer_tap, raster_tap, glide_tap
  local bank_writes = {}
  local fight
  local running = false

  local function in_stage_hook()
    local pc = h.cpu.state["CURPC"].value
    return pc >= 0x4d5d2 and pc < 0x4d60c
  end

  h.at(5, function()
    bank_tap = mem:install_write_tap(0x2ffff0, 0x2ffff1, "whpr_stage_bank", function(offset, data, mask)
      if mask == 0xffff and in_stage_hook() then
        bank_writes[#bank_writes + 1] = data
      end
    end)
    active_tap = mem:install_write_tap(0x105f02, 0x105f03, "whpr_stage_active", function(offset, data, mask)
      if mask & 0xff00 == 0 or not in_stage_hook() then return end
      local bank = data >> 8
      if not fight and bank ~= 0 then
        fight = {frame = h.frame(), banks = bank_writes, active = bank,
                 id = mem:read_u8(0x10b005), mode = mem:read_u8(0x105f00),
                 glide_reset = mem:read_u16(0x105f7a) == 0 and mem:read_u16(0x105f7c) == 0}
        running = true
      elseif fight then
        -- La suite du test concerne uniquement le premier chargement.
        running = false
      end
      bank_writes = {}
    end)
    timer_tap = mem:install_write_tap(0x105f04, 0x105f05, "whpr_stage_timer", function(offset, data, mask)
      if not running then return end
      -- B2_TINIT écrit un mot ; B2_TICK soustrait un octet à la fois.
      if mask == 0xffff and data == 0x0200 then
        fight.timer = data
        fight.initialized = true
      elseif fight.initialized then
        fight.timer = (fight.timer & ~mask) | (data & mask)
        if fight.timer == 0x0199 then fight.ticked = true end
      end
    end)
    raster_tap = mem:install_write_tap(0x105f0c, 0x105f0d, "whpr_stage_raster", function(offset, data, mask)
      if running and mask & 0x00ff ~= 0 and data & 0x00ff == 0xff then
        fight.raster = true
        fight.bank_in_ram = mem:read_u8(0x105f02)
      end
    end)
    glide_tap = mem:install_write_tap(0x105f7a, 0x105f7d, "whpr_stage_glide", function(offset, data, mask)
      if running and mask == 0xffff and data ~= 0 then
        fight.glide = true
      end
    end)
  end)

  local trap_script = os.getenv("WHPR_TRAPS_SCRIPT")
  local check_traps
  if trap_script and trap_script ~= "" then
    check_traps = dofile(trap_script)(h, function()
      return running and fight.id == stage and fight.mode == 1
    end)
  end

  local exit = h.exit
  h.exit = function(frame)
    h.at(frame, function()
      local errors = {}
      local function expect(value, detail)
        if not value then errors[#errors + 1] = detail end
      end
      expect(bank_tap and active_tap and timer_tap and raster_tap and glide_tap, "observateurs absents")
      expect(fight, "combat Deathmatch jamais chargé")
      if fight then
        print(string.format("STAGE f%d id=%02x DMACT=%02x banques=%s mode=%d raster=%s timer=%s tick=%s",
          fight.frame, fight.id, fight.active, table.concat(fight.banks, ","), fight.mode,
          tostring(fight.raster == true), tostring(fight.initialized == true), tostring(fight.ticked == true)))
        expect(fight.id == stage and fight.mode == 1, "stage ou mode inattendu")
        expect(#fight.banks == 2 and fight.banks[1] == 2 and fight.banks[2] == expected_bank,
               "séquence de banques du crochet incorrecte")
        expect(fight.active == expected_bank and fight.bank_in_ram == expected_bank,
               "DMACT différent de la banque attendue")
        expect(fight.raster, "initialisation du défilement ligne à ligne absente")
        expect(fight.initialized and fight.ticked, "minuterie 200 vers 199 non observée")
        expect(fight.glide_reset, "vitesse de glisse conservée du combat précédent")
        expect((fight.glide == true) == (stage == 0x15), "glisse absente du stage 0x15 ou active sur un autre stage")
      end
      if check_traps then check_traps(expect) end
      for _, detail in ipairs(errors) do print("ECHEC " .. detail) end
      print("WHPR_RESULT " .. name .. " " .. (#errors == 0 and "PASS" or "FAIL"))
    end)
    exit(frame)
  end
  h.snap = function() end
  play(h)
end

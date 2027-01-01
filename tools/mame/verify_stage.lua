-- Vérifie le premier combat après le forçage prévu par B2_STAGE.
return function(h)
  local name = assert(os.getenv("WHPR_STAGE_CASE"))
  local stage = assert(tonumber(os.getenv("S"), 16))
  local expected_bank = assert(tonumber(os.getenv("WHPR_STAGE_BANK")))
  local play = dofile(assert(os.getenv("WHPR_SCENARIO")))
  local mem = h.mem
  local bank_tap, active_tap, timer_tap, raster_tap, glide_tap
  local selector_tap, selector_entry
  local bank_writes = {}
  local fight
  local running = false
  local program
  local program_path = os.getenv("WHPR_BANK_IMAGE")
  if program_path then
    local file = assert(io.open(program_path, "rb"))
    program = file:read("*a")
    file:close()
  end

  local function matches_bank(bank)
    if not program then return nil end
    local start = (bank + 1) * 0x100000
    for offset = 0, 0xfffff do
      if mem:read_u8(0x200000 + offset) ~= program:byte(start + (offset ~ 1) + 1) then
        return false
      end
    end
    return true
  end

  local function in_stage_hook()
    local pc = h.cpu.state["CURPC"].value
    return pc >= 0x4d5ce and pc < 0x4d60e
  end

  h.start_stage = function(id)
    if not h.aes then h.coin(480); h.coin(580) end
    for k = 0, 8 do h.start1(500 + k * 60, 8) end
    for f = 1100, 2140, 40 do
      h.at(f, function() if not selector_entry then h.p1(f + 1, "A", 8) end end)
    end
    selector_tap = mem:install_write_tap(0x10e204, 0x10e205, "stage_selector", function()
      if selector_entry or h.cpu.state.CURPC.value ~= 0x24220a then return end
      selector_entry = h.frame()
      h.p1(selector_entry + 60, "Right", 8)
      h.p1(selector_entry + 115, "A", 8)
      h.at(selector_entry + 110, function()
        mem:write_u8(0x105f7e, 0xa5)
        mem:write_u8(0x105f7f, id)
      end)
    end)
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
                 bank_contents = matches_bank(expected_bank),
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

  -- Optional read-only raster diagnostics during the exact same trap replay.
  -- No extra controller input, forced positions, or altered game timings.
  local raster_script = os.getenv("WHPR_STAGE_RASTER")
  if raster_script and raster_script ~= "" then
    dofile(raster_script)(h, {
      stage = stage,
      active = function() return running and fight and fight.id == stage and fight.mode == 1 end,
    })
  end

  local exit = h.exit
  h.exit = function(frame)
    h.at(frame, function()
      local errors = {}
      local function expect(value, detail)
        if not value then errors[#errors + 1] = detail end
      end
      expect(bank_tap and active_tap and timer_tap and raster_tap and glide_tap and selector_tap, "observateurs absents")
      expect(selector_entry, "sélecteur Deathmatch jamais ouvert")
      expect(fight, "combat Deathmatch jamais chargé")
      if not selector_entry and not fight then
        print(string.format("WHPR_STAGE_SETUP PC=%06x stage=%02x",
          h.cpu.state.CURPC.value, mem:read_u8(0x10b005)))
      end
      if fight then
        print(string.format("STAGE f%d id=%02x DMACT=%02x banques=%s mode=%d raster=%s timer=%s tick=%s",
          fight.frame, fight.id, fight.active, table.concat(fight.banks, ","), fight.mode,
          tostring(fight.raster == true), tostring(fight.initialized == true), tostring(fight.ticked == true)))
        expect(fight.id == stage and fight.mode == 1, "stage ou mode inattendu")
        -- Le cartslot MVS peut remplacer le handler d'écriture après la pose du
        -- tap. Les octets de la fenêtre attestent la banque chargée sur les deux machines.
        if h.aes or not program or #fight.banks > 0 then
          expect(#fight.banks == 2 and fight.banks[1] == 2 and fight.banks[2] == expected_bank,
                 "séquence de banques du crochet incorrecte")
        end
        if program then expect(fight.bank_contents, "fenêtre de banque différente de la PROM") end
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

-- Musique Deathmatch de WH2 rejouée par l'extension Z80 (src/z80/rp.asm) : contrôle sous MAME.
-- WHPR_MUSIC_CASE :
--   music_16 / music_1c  combat DM sur le stage WHP 0x16 / 0x1C : « fc 04 <piste> » envoyé au début du round
--                        (1D / 16, pistes de WH2), pas de « fc ff », rejeu actif, timer A à la cadence de la piste
--                        sur ses premières secondes (relevé WH2 : 0x2F6 = 4,806 ms pour 1D, 0x2FF = 4,626 ms pour 16),
--                        notes FM écrites par le moteur (code de la banque 8, adresses Z80 0x8000-0xBFFF)
--   music_normal         combat NORMAL : rejeu jamais actif
return function(h)
  if not h.aes and os.getenv("GAME") ~= "wh2" then h.coin(480); h.coin(580) end
  local name = assert(os.getenv("WHPR_MUSIC_CASE"))
  local m = manager.machine
  local z = m.devices[":audiocpu"].spaces["program"]
  local zcpu = m.devices[":audiocpu"]
  local io_sp = m.devices[":audiocpu"].spaces["io"]
  local cases = { music_16 = {0x16, 0x1d, 4.806}, music_1c = {0x1c, 0x16, 4.626}, music_normal = {nil} }
  local stage, track, period = table.unpack(cases[name])
  local errors = {}
  local function expect(ok, detail) if not ok then errors[#errors + 1] = detail end end

  if stage then
    for f = 400, 2400, 50 do h.at(f, function() h.mem:write_u8(0x105f7e, 0xa5); h.mem:write_u8(0x105f7f, stage) end) end
  end
  for k = 0, 8 do h.start1(500 + k * 60, 8) end
  for k = 0, 6 do h.p1(1100 + k * 40, "A", 8) end
  if stage then h.p1(1900, "Right", 8) end
  h.p1(1950, "A", 8)

  local cmds, acks, keys, addr, active = {}, {}, 0, 0, false
  _G.vm = {}
  _G.vm[1] = h.mem:install_write_tap(0x320000, 0x320001, "vm", function(off, data, mask)
    if h.frame() > 2200 then cmds[#cmds + 1] = data & 0xff end
  end)
  _G.vm[2] = io_sp:install_write_tap(0x0000, 0xffff, "vmy", function(off, data, mask)
    local port = off & 0xff
    if port == 4 then addr = data & 0xff
    elseif port == 5 and h.frame() > 2600 then
      if addr == 0x27 and (data & 0x3f) == 0x1f then acks[#acks + 1] = m.time:as_double() end
      local pc = zcpu.state["PC"].value
      if addr == 0x28 and (data & 0xf0) ~= 0 and pc >= 0x8000 and pc < 0xc000 then keys = keys + 1 end
    end
  end)
  for f = 2400, 3200, 10 do h.at(f, function() if z:read_u8(0xfd40) ~= 0 then active = true end end) end

  h.at(3200, function()
    local seq = {}
    for i = 1, #cmds do seq[#seq + 1] = string.format("%02x", cmds[i]) end
    local s = table.concat(seq, " ")
    print("MUSIC commandes " .. s:sub(1, 120))
    if stage then
      expect(s:find(string.format("fc 04 %02x", track), 1, true) ~= nil, string.format("piste %02x non envoyée", track))
      expect(s:find("fc ff", 1, true) == nil, "« fc ff » envoyé (combat sans musique)")
      expect(active, "rejeu jamais actif")
      expect(keys > 20, string.format("%d notes FM du moteur seulement", keys))
      local gaps = {}
      for i = 2, #acks do gaps[#gaps + 1] = acks[i] - acks[i - 1] end
      table.sort(gaps)
      local med = #gaps > 0 and gaps[(#gaps + 1) // 2] * 1000 or 0
      print(string.format("MUSIC timer A %.3f ms, notes FM du moteur %d", med, keys))
      expect(math.abs(med - period) < 0.05, string.format("timer A %.3f ms au lieu de %.3f", med, period))
    else
      expect(not active, "rejeu actif en mode NORMAL")
      expect(keys == 0, "notes écrites par le moteur en mode NORMAL")
    end
    for _, detail in ipairs(errors) do print("ECHEC " .. detail) end
    print("WHPR_RESULT " .. name .. " " .. (#errors == 0 and "PASS" or "FAIL"))
    m:exit()
  end)
end

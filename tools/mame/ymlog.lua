-- Relevé des commandes son du 68000 (0x320000) et des écritures YM2610 du Z80 (ports 4-7) pendant un combat WH2.
-- Environnement : OUT = fichier de sortie, T1 = image de fin, T0 = image de début du relevé YM (défaut 0).
-- Même pilotage que w2st.lua (pièces, Start, choix du mode Deathmatch).
return function(h)
  local T0 = tonumber(os.getenv("T0") or "0"); local T1 = tonumber(os.getenv("T1") or "4000")
  h.hold(700,":AUDIO_COIN","Coin 1",30); h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end
  h.p1(1300,"Right",8); h.p1(1350,"A",8)
  local out = assert(io.open(assert(os.getenv("OUT")), "w"))
  local m = manager.machine
  local io_sp = m.devices[":audiocpu"].spaces["io"]
  _G.ymtaps = {}
  local taps = _G.ymtaps
  -- ALLOWUNTIL = image après laquelle même les commandes autorisées sont bloquées (la musique tourne alors seule).
  -- BLOCK = liste d'octets hexadécimaux (séparés par des virgules) remplacés par 0 à partir de l'image BLOCKFROM
  local blocked = {}
  for v in (os.getenv("BLOCK") or ""):gmatch("%x+") do blocked[tonumber(v, 16)] = true end
  local blockfrom = tonumber(os.getenv("BLOCKFROM") or "0")
  -- ALLOW = liste d'octets hexadécimaux : à partir de BLOCKFROM, toute autre commande est remplacée par 0 (musique seule)
  local allow, useallow = {}, os.getenv("ALLOW") ~= nil
  for v in (os.getenv("ALLOW") or ""):gmatch("%x+") do allow[tonumber(v, 16)] = true end
  taps[1] = h.mem:install_write_tap(0x320000, 0x320001, "snd68", function(off, data, mask)
    local v = data & 0xff
    local allowuntil = tonumber(os.getenv("ALLOWUNTIL") or "1000000")
    local drop = h.frame() >= blockfrom and ((useallow and (not allow[v] or h.frame() > allowuntil) and v ~= 0) or blocked[v])
    out:write(string.format("C %d %.6f %02x%s\n", h.frame(), m.time:as_double(), v, drop and " X" or ""))
    if drop then return data & ~mask & 0xffff end
  end)
  -- OUT (n),A place A dans l'octet haut de l'adresse : toute la plage est écoutée, les ports 4 à 7 sont filtrés
  taps[2] = io_sp:install_write_tap(0x0000, 0xffff, "ym", function(off, data, mask)
    local port = off & 0xff
    if port >= 4 and port <= 7 and h.frame() >= T0 then
      out:write(string.format("Y %.7f %d %02x\n", m.time:as_double(), port & 3, data & 0xff))
    end
  end)
  h.at(T1, function() out:close(); m:exit() end)
end

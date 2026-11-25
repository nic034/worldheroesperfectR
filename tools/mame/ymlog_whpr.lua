-- Relevé des commandes son (0x320000) et des écritures YM2610 pendant un combat DEATH MATCH de WHP R (console AES).
-- Environnement : OUT, T0 (début du relevé YM), T1 (fin), S = stage WHP forcé (hexadécimal, facultatif).
return function(h)
  local T0 = tonumber(os.getenv("T0") or "0"); local T1 = tonumber(os.getenv("T1") or "3000")
  local S = os.getenv("S")
  if S then for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,tonumber(S,16)) end) end end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  -- combat : coups pour déclencher des effets sonores
  for f=2300,T1,6 do h.p1(f,(f//6)%3==0 and "A" or ((f//6)%3==1 and "B" or "C"),2) end
  for f=2300,T1,90 do h.p1(f,(f//90)%2==0 and "Left" or "Right",40) end
  -- BLOCK = commandes (hexadécimal, séparées par des virgules) remplacées par 0 à partir de l'image BLOCKFROM
  local blocked = {}
  for v in (os.getenv("BLOCK") or ""):gmatch("%x+") do blocked[tonumber(v, 16)] = true end
  local blockfrom = tonumber(os.getenv("BLOCKFROM") or "0")
  local out = assert(io.open(assert(os.getenv("OUT")), "w"))
  local m = manager.machine
  local io_sp = m.devices[":audiocpu"].spaces["io"]
  local zcpu = m.devices[":audiocpu"]   -- ZPC=1 : adresse Z80 de l'écriture en 5e colonne
  _G.ymtaps = {}
  _G.ymtaps[1] = h.mem:install_write_tap(0x320000, 0x320001, "snd68", function(off, data, mask)
    local v = data & 0xff
    local drop = blocked[v] and h.frame() >= blockfrom
    out:write(string.format("C %d %.6f %02x%s\n", h.frame(), m.time:as_double(), v, drop and " X" or ""))
    if drop then return data & ~mask & 0xffff end
  end)
  _G.ymtaps[2] = io_sp:install_write_tap(0x0000, 0xffff, "ym", function(off, data, mask)
    local port = off & 0xff
    if port >= 4 and port <= 7 and h.frame() >= T0 then
      if os.getenv("ZPC") then
        out:write(string.format("Y %.7f %d %02x %04x\n", m.time:as_double(), port & 3, data & 0xff, zcpu.state["PC"].value))
      else
        out:write(string.format("Y %.7f %d %02x\n", m.time:as_double(), port & 3, data & 0xff))
      end
    end
  end)
  h.at(T1, function() out:close(); m:exit() end)
end

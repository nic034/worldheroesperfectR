-- Relevé d'une piste musicale Deathmatch de WH2 (MAME, système neogeo, jeu wh2) pour le rejeu dans WHP R.
-- Le jeu est mené jusqu'à un combat DEATH MATCH ; au début du combat le 68000 envoie au Z80 « fc <piste du stage> ».
-- L'octet de piste est remplacé par TRACK, puis toute autre commande son est remplacée par 0 (ignorée par le pilote) :
-- la musique joue seule. Les écritures YM2610 du Z80 (ports 4 à 7) sont notées pendant DUR secondes.
-- Environnement : OUT (fichier de sortie), TRACK (commande de la table alternative, hexadécimal), DUR (s, défaut 300).
-- Sortie : « S <temps> <piste> » au remplacement, puis « Y <temps> <port 0-3> <octet> » ; « E » à la fin.
return function(h)
  local track = tonumber(assert(os.getenv("TRACK")), 16)
  local dur = tonumber(os.getenv("DUR") or "300")
  local out = assert(io.open(assert(os.getenv("OUT")), "w"))
  local m = manager.machine
  local io_sp = m.devices[":audiocpu"].spaces["io"]
  local stage_tracks = {[0x1d] = true, [0x28] = true, [0x50] = true, [0x16] = true}
  local state, t0 = "wait", nil          -- wait -> fc (fc vu) -> run (piste remplacée)

  h.hold(700, ":AUDIO_COIN", "Coin 1", 30); h.hold(780, ":AUDIO_COIN", "Coin 1", 30)
  h.start1(860, 10); h.start1(1000, 10)
  for k = 0, 2 do h.p1(1050 + k * 30, "A", 8) end
  h.p1(1300, "Right", 8); h.p1(1350, "A", 8)       -- MODE SELECT : DEATH MATCH

  _G.wh2mus = {}
  _G.wh2mus[1] = h.mem:install_write_tap(0x320000, 0x320001, "cmd", function(off, data, mask)
    local v = data & 0xff
    if state == "run" then return data & ~mask & 0xffff end
    if h.frame() < 1800 then return end
    if state == "fc" and stage_tracks[v] then
      state = "run"; t0 = m.time:as_double()
      out:write(string.format("S %.7f %02x\n", t0, track))
      local nv = (data & ~mask) | ((track << 8 | track) & mask)
      return nv & 0xffff
    end
    state = (v == 0xfc) and "fc" or "wait"
  end)
  _G.wh2mus[2] = io_sp:install_write_tap(0x0000, 0xffff, "ym", function(off, data, mask)
    local port = off & 0xff
    if state == "run" and port >= 4 and port <= 7 then
      out:write(string.format("Y %.7f %d %02x\n", m.time:as_double(), port - 4, data & 0xff))
    end
  end)
  emu.register_frame_done(function()
    if state == "run" and m.time:as_double() - t0 >= dur then
      out:write("E\n"); out:close(); state = "done"; m:exit()
    elseif state ~= "run" and state ~= "done" and h.frame() > 3000 then
      out:write("X debut de combat non trouve\n"); out:close(); state = "done"; m:exit()
    end
  end)
end

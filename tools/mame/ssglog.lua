-- Effets SSG du MODE SELECT (WH2 0xEE curseur, 0xEC validation) : écritures YM2610 des registres SSG 0x00-0x0D
-- relevées après chaque commande, pour comparer WH2 et WHP R.
-- GAME = wh2 ou autre ; sortie : « C t cmd » (commande 68000) et « S t reg val » (t en ms depuis la commande 0xEB-0xEE)
return function(h)
  local wh2 = os.getenv("GAME") == "wh2"
  local R, A = wh2 and 1300 or 1900, wh2 and 1350 or 1950
  if wh2 then
    h.hold(700,":AUDIO_COIN","Coin 1",30); h.hold(780,":AUDIO_COIN","Coin 1",30)
    h.start1(860,10); h.start1(1000,10)
    for k=0,2 do h.p1(1050+k*30,"A",8) end
  else
    for k=0,8 do h.start1(500+k*60,8) end
    for k=0,6 do h.p1(1100+k*40,"A",8) end
  end
  h.p1(R,"Right",8); h.p1(A,"A",8)
  local m = manager.machine
  local t0, addr = nil, 0
  _G.ssgtaps = {}
  _G.ssgtaps[1] = h.mem:install_write_tap(0x320000, 0x320001, "snd", function(off, data, mask)
    local v = (off & 1) == 0 and (data >> 8) or (data & 0xff)
    if h.frame() > R - 20 then
      if v >= 0xeb and v <= 0xee then t0 = m.time:as_double() end
      print(string.format("C %d %02x", h.frame(), v))
    end
  end)
  _G.ssgtaps[2] = m.devices[":audiocpu"].spaces["io"]:install_write_tap(0x0000, 0xffff, "ym", function(off, data, mask)
    local port = off & 0xff
    if port == 4 then addr = data & 0xff
    elseif port == 5 and t0 and addr < 0x0e then
      print(string.format("S %7.1f %02x %02x", (m.time:as_double() - t0) * 1000, addr, data & 0xff))
    end
  end)
  h.exit(A + 120)
end

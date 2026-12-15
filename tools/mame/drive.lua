-- generic harness: DRIVE_SCRIPT is a lua file returning a function(h) that receives helper api and schedules events
-- MAME runs the autoboot script again after a soft reset. Its existing Lua
-- callbacks survive the reset and must keep ownership of the input ports.
if _G.whpr_drive_started then return end
_G.whpr_drive_started = true

local m = manager.machine
local frame = 0
local sched = {}   -- {frame=, fn=}
local H = {}
local function fld(tag,name) return m.ioport.ports[tag].fields[name] end
H.frame = function() return frame end
H.at = function(f, fn) sched[#sched+1] = {f=f, fn=fn} end
H.hold = function(f, tag, name, dur)
  dur = dur or 4
  H.at(f, function() fld(tag,name):set_value(1) end)
  H.at(f+dur, function() fld(tag,name):set_value(0) end)
end
H.coin = function(f) H.hold(f, ":AUDIO_COIN", "Coin 1", 4) end
local AES = m.ioport.ports[":ctrl1:joy:JOY"] ~= nil
H.aes = AES
H.start1 = function(f,d) if AES then H.hold(f, ":ctrl1:joy:START_SELECT", "P1 Start", d or 4) else H.hold(f, ":edge:joy:START", "1 Player Start", d or 4) end end
H.start2 = function(f,d) if AES then H.hold(f, ":ctrl2:joy:START_SELECT", "P2 Start", d or 4) else H.hold(f, ":edge:joy:START", "2 Players Start", d or 4) end end
H.p1 = function(f, name, dur) H.hold(f, AES and ":ctrl1:joy:JOY" or ":edge:joy:JOY1", "P1 "..name, dur) end
H.p2 = function(f, name, dur) H.hold(f, AES and ":ctrl2:joy:JOY" or ":edge:joy:JOY2", "P2 "..name, dur) end
H.J1 = function() return m.ioport.ports[AES and ":ctrl1:joy:JOY" or ":edge:joy:JOY1"].fields end
H.J2 = function() return m.ioport.ports[AES and ":ctrl2:joy:JOY" or ":edge:joy:JOY2"].fields end
H.snap = function(f, path)
  H.at(f, function() m.screens[":screen"]:snapshot(path) end)
end
H.exit = function(f) H.at(f, function() m:exit() end) end
H.mem = m.devices[":maincpu"].spaces["program"]
H.cpu = m.devices[":maincpu"]
H.m = m
local standard_x = 0x2f2ea
local inline_motion = H.mem:read_u32(0x16088) == 0x4ef90002 and H.mem:read_u16(0x1608c) == 0xf2d0
  and H.mem:read_u32(standard_x) == 0xd16d0002
H.native_x_write = function(pc) return pc == 0x9c58 or (inline_motion and pc == standard_x) end
-- Existing combat scenarios request the default speed. Dedicated menu replays
-- own the speed inputs whenever WHPR_NATIVE_TURBO is set.
if (os.getenv("WHPR_NATIVE_TURBO") or "") == "" then
  local turbo = os.getenv("WHPR_DECOR_SPEED") == "turbo"
  H.speed_default = H.mem:install_write_tap(0x105f80, 0x105f81, "whpr-default-speed", function(_, data, mask)
    if mask & 0x00ff == 0 or data & 0xff ~= 1 then return end
    if H.mem:read_u32(0x1d7c0) ~= 0x4eb90002 or H.mem:read_u16(0x1d7c4) ~= 0xcd2c then return end
    local players = H.mem:read_u8(0x10b408) & 3
    local confirm = players == 2 and H.p2 or H.p1
    if turbo then confirm(frame+9, "Down", 4) end
    H.at(frame+14, function()
      if H.mem:read_u8(0x105f81) == 1 then confirm(frame+1, "A", 5) end
    end)
  end)
end
-- Optional, read-only hardware observer. Install it before the scenario so
-- scenario failures cannot silently disable instrumentation.
if os.getenv("WHPR_HW_TRACE") then
  local source = debug.getinfo(1, "S").source:sub(2)
  local directory = source:match("^(.*[/\\])") or ""
  dofile(directory .. "hardware_watch.lua")(H)
end
local fn = dofile(os.getenv("DRIVE_SCRIPT"))
fn(H)
-- TILES=préfixe : relevé des tuiles de WH2 affichées (numéro >= 0x40000), écrit à la sortie (outil d'élagage des C-ROM)
local TILES = os.getenv("TILES")
if TILES then
  local vram = emu.item(m.devices[":spritegen"].items["0/m_videoram"])
  local seen = {}
  emu.register_frame_done(function()
    for s = 1, 380 do
      local s3 = vram:read(0x8200 + s); local h = s3 & 0x3f
      if (s3 & 0x40) ~= 0 then h = _G.__th or 0 else _G.__th = h end
      for r = 0, math.min(h, 32) - 1 do
        local at = vram:read(s * 64 + 2 * r + 1)
        local t = vram:read(s * 64 + 2 * r) | (((at >> 4) & 0xf) << 16)
        if t >= 0x40000 then
          if (at & 8) ~= 0 then for k = 0, 7 do seen[(t & ~7) + k] = true end
          elseif (at & 4) ~= 0 then for k = 0, 3 do seen[(t & ~3) + k] = true end
          else seen[t] = true end
        end
      end
    end
  end)
  emu.register_stop(function()
    math.randomseed(os.time() + math.floor(os.clock() * 1e6)); local f = assert(io.open(TILES .. "." .. math.random(1, 1e9), "w"))
    for t in pairs(seen) do f:write(string.format("%x\n", t - 0x40000)) end
    f:close()
  end)
end
emu.register_frame_done(function()
  frame = frame + 1
  for _,e in ipairs(sched) do if e.f == frame then e.fn() end end
end)

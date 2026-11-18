-- generic harness: DRIVE_SCRIPT is a lua file returning a function(h) that receives helper api and schedules events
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
local fn = dofile(os.getenv("DRIVE_SCRIPT"))
fn(H)
emu.register_frame_done(function()
  frame = frame + 1
  for _,e in ipairs(sched) do if e.f == frame then e.fn() end end
end)

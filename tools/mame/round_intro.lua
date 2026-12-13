-- Capture the displayed frame and the FIX clock cells during the first DM intro.
return function(h)
  local script = debug.getinfo(1, 'S').source:sub(2)
  local directory = assert(script:match('^(.*[/\\])'))
  dofile(directory .. 'verify_stage.lua')(h)

  local output = assert(os.getenv('OUT'))
  local vram = emu.item(h.m.devices[':spritegen'].items['0/m_videoram'])
  local screen = assert(h.m.screens[':screen'])
  local mem = h.mem
  local stage = assert(tonumber(os.getenv('S'), 16))
  local expected_bank = assert(tonumber(os.getenv('WHPR_STAGE_BANK')))
  local trace = assert(io.open(output .. '/intro.csv', 'w'))
  trace:write('frame,stage,bank,phase,lock,timer,fix0,fix1,fix2\n')
  local start, reached_199, unlocked, reached_198

  emu.register_frame_done(function()
    local frame = h.frame()
    local bank = mem:read_u8(0x105f02)
    local phase = mem:read_u8(0x10b004)
    local lock = mem:read_u8(0x10c120)
    if not start and (bank ~= expected_bank or mem:read_u8(0x10b005) ~= stage or phase ~= 2) then return end
    start = start or frame
    local timer = mem:read_u16(0x105f04)
    local cell = mem:read_u8(0x10b40f) == 0 and 0x7263 or 0x7261
    local snapshot = string.format('%s/intro-%04d.png', output, frame)
    assert(not screen:snapshot(snapshot), 'Could not save intro capture')
    trace:write(('%d,%02x,%02x,%02x,%02x,%04x,%04x,%04x,%04x\n'):format(
      frame, stage, bank, phase, lock, timer, vram:read(cell), vram:read(cell + 32), vram:read(cell + 64)))
    if timer == 0x0199 and not reached_199 then reached_199 = frame end
    if reached_199 and lock == 0 and not unlocked then unlocked = frame end
    if timer == 0x0198 and not reached_198 then reached_198 = frame end
    if (unlocked and reached_198 and frame >= reached_198 + 3) or frame >= start + 360 then
      assert(trace:close())
      print(('ROUND_INTRO start=%d first_199=%s unlocked=%s first_198=%s'):format(
        start, tostring(reached_199), tostring(unlocked), tostring(reached_198)))
      h.m:exit()
    end
  end)
end

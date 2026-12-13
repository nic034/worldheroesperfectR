-- Observe the preview's native X writes without changing memory or input.
return function(h, active)
  local mem, cpu = h.mem, h.cpu
  local native = assert(tonumber(os.getenv('WHPR_TURBO_NATIVE_PC'), 16))
  local scaled = assert(tonumber(os.getenv('WHPR_TURBO_SCALED_PC'), 16))
  local taps, unbiased, faster, errors = {}, {0, 0}, {0, 0}, 0
  for player = 1, 2 do
    local x = 0x100002 + (player - 1) * 0x100
    taps[player] = mem:install_write_tap(x, x + 1, 'turbo-native-delta', function(_, data, mask)
      if mask ~= 0xffff or not active() then return end
      local pc = cpu.state.CURPC.value
      if pc ~= native and pc ~= scaled then return end
      local velocity = cpu.state.D0.value & 0xffff
      if velocity >= 0x8000 then velocity = velocity - 0x10000 end
      local extra = math.abs(velocity) // 8
      if velocity < 0 then extra = -extra end
      local proposed = mem:read_u16(x) + velocity + (pc == scaled and extra or 0)
      if data ~= (proposed & 0xffff) then errors = errors + 1 end
      if pc == scaled and extra ~= 0 then faster[player] = faster[player] + 1 end
      if pc == native and velocity ~= 0 then unbiased[player] = unbiased[player] + 1 end
    end)
  end
  local stop = emu.add_machine_stop_notifier(function()
    print(('TURBO_NATIVE flag=%02x standard=%d,%d scaled=%d,%d errors=%d'):format(
      mem:read_u8(0x105f80), unbiased[1], unbiased[2], faster[1], faster[2], errors))
  end)
  _G.whpr_turbo_native_probe = {taps, stop}
end

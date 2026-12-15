-- Experimental Turbo movement at the native display cadence. No ROM writes.
return function(h, active)
  local mem, cpu = h.mem, h.cpu
  local taps, forward, backward = {}, 0, 0
  for player = 0, 1 do
    local object = 0x100000 + player * 0x100
    taps[#taps + 1] = mem:install_write_tap(object + 2, object + 3, 'turbo-walk', function(_, data, mask)
      if mask ~= 0xffff or not h.native_x_write(cpu.state.CURPC.value) or not active() then return end
      local state = (mem:read_u16(object + 0x60da) - mem:read_u16(object + 0x64)) & 0xffff
      if state ~= 9 and state ~= 10 then return end
      if mem:read_u8(0x105f00) == 1 and mem:read_u8(0x10b005) == 0x15 then return end
      local velocity = cpu.state.D0.value & 0xffff
      if velocity >= 0x8000 then velocity = velocity - 0x10000 end
      local extra = math.abs(velocity) // 8
      if extra == 0 then return end
      if state == 9 then forward = forward + 1 else backward = backward + 1 end
      return (data + (velocity < 0 and -extra or extra)) & 0xffff
    end)
  end
  local stop = emu.add_machine_stop_notifier(function()
    print(('TURBO_WALK forward=%d backward=%d'):format(forward, backward))
  end)
  _G.whpr_turbo_movement = {taps, stop}
end

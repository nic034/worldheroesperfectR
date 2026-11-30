-- Verify the title sweep and sprite cleanup without writing to game RAM.
return function(h)
  local vram = emu.item(h.m.devices[":spritegen"].items["0/m_videoram"])
  local screen = h.m.screens[":screen"]
  local out = assert(os.getenv("OUT"))
  local normal, reveal, shine, errors, appearances, leakage = 0, 0, 0, 0, 0, 0
  local captured, previous_age = {}, nil

  local function tile_expected(age, column, row)
    local phase = ((age & 127) // 3) * 2 - 14
    local offset = phase - 2*column + ((13-row) & 14)
    local hidden = age < 128 and offset < 0
    local tile = hidden and 0x8000 or 0x8000+column*14+row
    local attr = 0xfa10
    if offset >= 2 and offset <= 6 then
      attr = 0xf810
    elseif offset >= 0 and offset <= 10 then
      attr = 0xf910
    end
    return tile, attr, hidden
  end

  emu.register_frame_done(function()
    local frame = h.frame()
    local active = vram:read(355*64) == 0x8000 and vram:read(0x8200+355) == 0xf80e
    if active then
      local tag = vram:read(355*64+62)
      local age = tag & 255
      local expected_age = 0
      if previous_age then
        expected_age = previous_age == 255 and 128 or previous_age+1
      else
        appearances = appearances+1
        print("TITLE_ENTER", frame)
      end
      if tag >> 8 ~= 0x57 or age ~= expected_age then errors = errors+1 end
      if vram:read(0x73b0) ~= 0x0520 or vram:read(0x73d0) ~= 0x0520 then
        errors = errors+1
      end
      local covered, glowing = 0, 0
      for column=0,19 do
        local sprite = 355+column
        if vram:read(0x8200+sprite) ~= 0xf80e or vram:read(0x8000+sprite) ~= 0x0fff
            or vram:read(0x8400+sprite) ~= column*0x800 then
          errors = errors+1
        end
        for row=0,13 do
          local slot = sprite*64+2*row
          local tile, attr, hidden = tile_expected(age,column,row)
          if vram:read(slot) ~= tile or vram:read(slot+1) ~= attr then
            errors = errors+1
          end
          if column>=2 and column<18 and row<8 then
            if hidden then covered = covered+1 end
            if attr ~= 0xfa10 then glowing = glowing+1 end
          end
        end
      end
      local phase
      if covered > 0 then
        reveal = reveal+1
        if age == 36 then phase = 2 end
      elseif glowing == 0 then
        normal = normal+1
        phase = 0
      else
        shine = shine+1
        if age == 164 then phase = 1 end
      end
      if phase and not captured[phase] then
        screen:snapshot(out.."/title_"..phase..".png")
        captured[phase] = true
      end
      previous_age = age
    else
      if previous_age then
        print("TITLE_EXIT", frame)
        if vram:read(355*64+62) ~= 0 then errors = errors+1 end
      end
      previous_age = nil
      for sprite=355,374 do
        local tile = vram:read(sprite*64)
        local attr = vram:read(sprite*64+1)
        if (vram:read(0x8200+sprite) & 63) > 0 and tile >= 0x8000 and tile < 0x8118
            and (attr == 0xf810 or attr == 0xf910 or attr == 0xfa10) then
          leakage = leakage+1
        end
      end
    end
    if frame >= 8000 then
      print(string.format("TITLE_RESULT normal=%d reveal=%d shine=%d errors=%d appearances=%d leakage=%d",
        normal, reveal, shine, errors, appearances, leakage))
      h.m:exit()
    end
  end)
end

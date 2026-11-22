return function(h)
  local work = os.getenv("WHPR_WORK_DIR") or "work"
  h.hold(700,":AUDIO_COIN","Coin 1",30)
  h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end

  local function words(first, last, step, read)
    local data = {}
    for addr = first,last,step do
      data[#data + 1] = string.pack(">I2", read(addr))
    end
    return table.concat(data)
  end

  local function save(name, data)
    local f = assert(io.open(work .. "/" .. name,"wb"))
    assert(f:write(data))
    assert(f:close())
  end

  local bank = "?"
  local done = false
  h.at(5,function()
    local spritegen = assert(h.m.devices[":spritegen"], "LSPC : périphérique spritegen absent")
    local index = assert(spritegen.items["0/m_videoram"], "LSPC : état m_videoram indisponible")
    local vram = emu.item(index)
    assert(vram.size == 2 and vram.count == 0x8800, "LSPC : taille VRAM inattendue")

    _G.pb=h.mem:install_write_tap(0x3a0000,0x3a001f,"pb",function(off,data,mask)
      if off==0x3a000e then bank="1" elseif off==0x3a001e then bank="0" end
    end)
    _G.e=h.mem:install_write_tap(0x10e204,0x10e205,"e",function(off,data,mask)
      if not done and h.cpu.state["CURPC"].value==0x4220a then
        local function read_cpu(addr) return h.mem:read_u16(addr) end
        local ram = words(0x100000,0x10fffe,2,read_cpu)
        local palette = words(0x400000,0x401ffe,2,read_cpu)
        local video = words(0,0x87ff,1,function(addr) return vram:read(addr) end)
        save("wh2_ms_ram.bin",ram)
        save("wh2_ms_pal.bin",palette)
        save("wh2_ms_vram.bin",video)
        done = true
        print("SNAP frame",h.frame(),"palbank",bank)
      end
    end)
  end)
  h.at(1200,function()
    if not done then io.stderr:write("MODE SELECT : point de capture non atteint\n") end
  end)
  h.exit(1200)
end

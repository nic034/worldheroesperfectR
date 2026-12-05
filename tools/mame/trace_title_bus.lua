-- Read-only bus trace for the published title. Run via drive.lua.
-- No RAM writes, no forced bank changes, no assumptions about animation phase.
return function(h)
  local out=assert(os.getenv("OUT"))
  local f=assert(io.open(out.."/title_bus.tsv","w"))
  f:write("frame\ttime\tpc\tsr\taddress\tdata\tmask\n")
  local taps={}
  local function watch(lo,hi,name)
    taps[#taps+1]=h.mem:install_write_tap(lo,hi,name,function(address,data,mask)
      local pc=h.cpu.state["CURPC"].value
      local sr=h.cpu.state["SR"].value
      f:write(string.format("%d\t%s\t%x\t%x\t%x\t%x\t%x\n",
        h.frame(),tostring(h.m.time),pc,sr,address,data,mask))
    end)
  end
  watch(0x2ffff0,0x2ffff1,"title_bank")
  watch(0x3c0000,0x3c000b,"title_lspc")
  watch(0x401f00,0x401f5f,"title_palette")
  local v=emu.item(h.m.devices[":spritegen"].items["0/m_videoram"])
  local frames=assert(io.open(out.."/title_scb.tsv","w"))
  frames:write("frame\tsprite\tscb2\tscb3\tscb4\ttile\tattr\n")
  local limit=tonumber(os.getenv("WHPR_TRACE_FRAMES") or "8000")
  emu.register_frame_done(function()
    local n=h.frame()
    if v:read(0x8200+355)==0xf80e then
      for s=1,380 do
        frames:write(string.format("%d\t%d\t%x\t%x\t%x\t%x\t%x\n",n,s,
          v:read(0x8000+s),v:read(0x8200+s),v:read(0x8400+s),
          v:read(s*64),v:read(s*64+1)))
      end
    end
    if n>=limit then h.m:exit() end
  end)
  emu.register_stop(function()
    f:close();frames:close()
    print("TITLE_BUS_TRACE_COMPLETE")
  end)
end

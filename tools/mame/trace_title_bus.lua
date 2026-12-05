-- Read-only trace; MAME timestamps are not guaranteed bus-cycle accurate.
-- Run through drive.lua. OUT must exist. Optional WHPR_TRACE_FRAMES.
return function(h)
  local out=assert(os.getenv("OUT"))
  local limit=assert(tonumber(os.getenv("WHPR_TRACE_FRAMES") or "8000"))
  assert(limit>=1 and limit%1==0)
  local f=assert(io.open(out.."/title_bus.tsv","w"))
  f:write("frame\ttime_s\tpc\tsr\top\taddress\tdata\tmask\tto_vblank_start\tto_vblank_end\n")
  local taps={}
  local screen=h.m.screens[":screen"]
  local function record(op,address,data,mask)
    local pc=h.cpu.state["CURPC"].value
    -- Include original engine IRQ ACKs and all patched routine accesses.
    if not ((pc>=0x230200 and pc<0x231000) or
            (pc>=0x4d7b8 and pc<0x4d840) or
            address==0x3c000c or address==0x2ffff0) then return end
    f:write(string.format("%d\t%.12f\t%x\t%x\t%s\t%x\t%x\t%x\t%.12f\t%.12f\n",
      screen.frame_number,h.m.time:as_double(),pc,h.cpu.state["SR"].value,op,address,data,mask,screen:time_until_vblank_start(),screen:time_until_vblank_end()))
  end
  local function watch(lo,hi,name,read)
    local cb=function(address,data,mask) record(read and "R" or "W",address,data,mask) end
    if read then
      taps[#taps+1]=h.mem:install_read_tap(lo,hi,name,cb)
    else
      taps[#taps+1]=h.mem:install_write_tap(lo,hi,name,cb)
    end
  end
  watch(0x2ffff0,0x2ffff1,"title_bank",false)
  watch(0x3c0000,0x3c000f,"title_lspc_write",false)
  watch(0x3c0000,0x3c0003,"title_lspc_read",true)
  watch(0x401f00,0x401f5f,"title_palette",false)
  local v=emu.item(h.m.devices[":spritegen"].items["0/m_videoram"])
  local frames=assert(io.open(out.."/title_scb.tsv","w"))
  local meta=assert(io.open(out.."/title_frames.tsv","w"))
  frames:write("frame\tsprite\tscb2\tscb3\tscb4\ttile_words\n")
  meta:write("frame\ttime_s\ttag\tscb3\tactive\n")
  local previous=false
  local count=0
  emu.register_frame_done(function()
    count=count+1
    local n=screen.frame_number
    local tag=v:read(355*64+62)
    local scb3=v:read(0x8200+355)
    local active=scb3==0xf80e or (tag>>8)==0x57
    meta:write(string.format("%d\t%.12f\t%x\t%x\t%d\n",n,h.m.time:as_double(),tag,scb3,active and 1 or 0))
    if active or previous then
      for s=0,380 do
        local words={}
        if s>=355 and s<=374 then
          for i=0,27 do words[#words+1]=string.format("%04x",v:read(s*64+i)) end
        end
        frames:write(string.format("%d\t%d\t%x\t%x\t%x\t%s\n",n,s,
          v:read(0x8000+s),v:read(0x8200+s),v:read(0x8400+s),table.concat(words,",")))
      end
      if os.getenv("WHPR_CAPTURE_ALL")=="1" then
        local err=screen:snapshot(string.format("%s/frame_%08d.png",out,n))
        assert(not err,tostring(err))
      end
    end
    previous=active
    if count>=limit then h.m:exit() end
  end)
  emu.register_stop(function()
    -- Keep taps alive through the session; release only on stop.
    for _,tap in ipairs(taps) do tap:remove() end
    f:close();frames:close();meta:close()
    print("TITLE_BUS_TRACE_COMPLETE frames="..count)
  end)
end

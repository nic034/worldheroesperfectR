return function(h)
  local work = os.getenv("WHPR_WORK_DIR") or "work"
  h.hold(700,":AUDIO_COIN","Coin 1",30)
  h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end
  local bank="?"; local done=false
  h.at(5,function()
    _G.pb=h.mem:install_write_tap(0x3a0000,0x3a001f,"pb",function(off,data,mask)
      if off==0x3a000e then bank="1" elseif off==0x3a001e then bank="0" end
    end)
    _G.e=h.mem:install_write_tap(0x10e204,0x10e205,"e",function(off,data,mask)
      if not done and h.cpu.state["CURPC"].value==0x4220a then
        done=true
        local f=assert(io.open(work .. "/wh2_ms_pal.bin","wb"))
        local t={} for a=0x400000,0x401ffe,2 do local v=h.mem:read_u16(a); t[#t+1]=string.char(v>>8,v&0xff) end
        f:write(table.concat(t)); f:close()
        print("SNAP frame",h.frame(),"palbank",bank)
        local g=assert(io.open(work .. "/wh2_ms_ram.bin","wb"))
        local u={} for a=0x100000,0x10ffff,2 do local v=h.mem:read_u16(a); u[#u+1]=string.char(v>>8,v&0xff) end
        g:write(table.concat(u)); g:close()
      end
    end)
  end)
  h.exit(1200)
end

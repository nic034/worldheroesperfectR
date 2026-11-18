return function(h)
  local scen=os.getenv("SCEN") or "1p"
  h.hold(700,":AUDIO_COIN","Coin 1",30)
  h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end
  h.p1(1180,"Right",6); h.p1(1200,"A",8)
  local st={}  -- addr -> 'r' or 'w' first access
  local on=false
  h.at(5,function()
    _G.e=h.mem:install_write_tap(0x10e204,0x10e205,"e",function(off,data,mask)
      if not on and h.cpu.state["CURPC"].value==0x4220a then on=true; print("ON",h.frame()) end
    end)
    _G.r=h.mem:install_read_tap(0x100000,0x10f2ff,"r",function(off,data,mask)
      if on then local pc=h.cpu.state["CURPC"].value
        if pc>=0x200000 or (pc>=0x40000 and pc<0x50000) or (pc>=0x8000 and pc<0x20000) then
          if mask&0xff00~=0 and st[off]==nil then st[off]='r' end
          if mask&0x00ff~=0 and st[off+1]==nil then st[off+1]='r' end
        end end
    end)
    _G.w=h.mem:install_write_tap(0x100000,0x10f2ff,"w",function(off,data,mask)
      if on then
        if mask&0xff00~=0 and st[off]==nil then st[off]='w' end
        if mask&0x00ff~=0 and st[off+1]==nil then st[off+1]='w' end
      end
    end)
  end)
  h.at(1215,function() on=false
    local f=io.open("/home/claude/work/wh2_ms_rbw.txt","w")
    for a,v in pairs(st) do f:write(string.format("%06x %s\n",a,v)) end f:close()
  end)
  h.exit(1216)
end

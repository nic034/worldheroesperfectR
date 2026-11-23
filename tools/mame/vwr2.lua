return function(h)
  h.hold(700,":AUDIO_COIN","Coin 1",30); h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end
  h.p1(1300,"Right",8); h.p1(1350,"A",8)
  for f=2100,2600,4 do h.p1(f,"A",2) end
  local cpu=manager.machine.devices[":maincpu"]
  local scr=manager.machine.screens[":screen"]
  local cnt={}
  h.at(2000,function() _G.vt2=h.mem:install_write_tap(0x3c0000,0x3c000f,"va",function(off,data,mask)
      if off&0xe~=0 then return end
      local ok,k=pcall(function() local pc=cpu.state["CURPC"].value
        local t=scr:time_until_vblank_start(); if type(t)~="number" then t=t:as_double() end; local sp=scr.scan_period; if type(sp)~="number" then sp=sp:as_double() end; local v=240-math.floor(t/sp)
        return string.format("%06x %d",pc, v//32*32) end)
      if not ok then k="ERR "..tostring(k) end
      cnt[k]=(cnt[k] or 0)+1 end) end)
  h.at(2200,function() cnt={} end)
  h.at(2600,function() for k,n in pairs(cnt) do print("N "..k.." "..n) end end)
  h.snap(2600,"/home/claude/snap/vwr2.png")
  h.exit(2601)
end

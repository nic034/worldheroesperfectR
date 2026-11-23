return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  h.at(2700,function() h.mem:write_u8(0x10600c,2) end)
  local cpu=manager.machine.devices[":maincpu"]
  local scr=manager.machine.screens[":screen"]
  local cnt={}
  h.at(2600,function() _G.vt2=h.mem:install_write_tap(0x3c0000,0x3c000f,"va",function(off,data,mask)
      if off&0xe~=0 then return end
      local ok,k=pcall(function() local pc=cpu.state["CURPC"].value; local t=scr:time_until_vblank_start(); if type(t)~="number" then t=t:as_double() end; local sp=scr.scan_period; if type(sp)~="number" then sp=sp:as_double() end; local v=240-math.floor(t/sp)
        return string.format("%06x v%s",pc, (v>=16 and v<240) and "A" or "B")..string.format(" %d",v//32*32) end)
      if not ok then k="ERR "..tostring(k) end
      cnt[k]=(cnt[k] or 0)+1 end) end)
  h.at(2690,function() cnt={} end)
  h.at(2700,function() for k,n in pairs(cnt) do print("N "..k.." "..n) end end)
  h.at(2715,function() cnt={} end)
  h.at(2725,function() for k,n in pairs(cnt) do print("W "..k.." "..n) end end)
  h.exit(2726)
end

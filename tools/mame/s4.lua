return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  for k=0,80 do h.p1(2300+k*15,({"A","B","C","D"})[k%4+1],6) end
  local io=h.m.devices[":audiocpu"].spaces["io"]
  local n=0; local fm=0
  h.at(2200,function()
    _G.it=io:install_write_tap(0x0000,0xffff,"ym",function(off,data,mask)
      local p=off&0xff
      if p==7 then n=n+1 elseif p==5 then fm=fm+1 end
    end)
  end)
  h.at(3600,function() print("YM portB writes",n,"portA writes",fm, string.format("z80pc=%04x",h.m.devices[":audiocpu"].state["PC"].value)) end)
  h.exit(3601)
end

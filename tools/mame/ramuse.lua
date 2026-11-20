-- adresses écrites dans 0x10D000-0x10F2FF (par pas de 2) pendant : jeu normal court + combat DM + temps écoulé
return function(h)
  local W={}
  h.at(300,function() _G.rt=h.mem:install_write_tap(0x10d000,0x10f2ff,"ru",function(off,data,mask)
      local pc=h.cpu.state["CURPC"].value
      local k=off&0xfffffe
      if pc<0xc00000 and pc~=0xd8d6 then W[k]=W[k] or {}; W[k][pc]=true end end) end)
  for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,0x1c) end) end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  for f=2650,3600,6 do h.p1(f,"C",3) end
  h.at(3700,function() h.mem:write_u16(0x105f04,0x0003) end)
  h.at(3790,function()
    local ks={} for k,_ in pairs(W) do ks[#ks+1]=k end table.sort(ks)
    local f=io.open("/tmp/ramuse.txt","w") for _,k in ipairs(ks) do local p={} for q,_ in pairs(W[k]) do p[#p+1]=string.format("%06x",q) end f:write(string.format("%06x %s\n",k,table.concat(p,","))) end f:close() end)
  h.exit(3791)
end

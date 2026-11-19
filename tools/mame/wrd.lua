return function(h)
  local dm = os.getenv("DM")=="1"
  h.hold(700,":AUDIO_COIN","Coin 1",30)
  h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end
  if dm then h.p1(1300,"Right",8) end
  h.p1(1350,"A",8)
  local seen={}
  h.at(1400,function()
    _G.rt=h.mem:install_read_tap(0x000000,0x2fffff,"rd",function(off,data,mask)
      seen[off>>8]=true
    end)
  end)
  h.at(2800,function()
    local f=io.open(os.getenv("OUT"),"w")
    for k,_ in pairs(seen) do f:write(string.format("%06x\n",k<<8)) end
    f:close()
  end)
  h.exit(2802)
end

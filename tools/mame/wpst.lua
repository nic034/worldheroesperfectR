return function(h)
  local T0=tonumber(os.getenv("T0") or "1400"); local T1=tonumber(os.getenv("T1") or "2600")
  h.hold(700,":AUDIO_COIN","Coin 1",30)
  h.start1(800,10); h.start1(900,10)
  for k=0,4 do h.p1(1000+k*40,"A",8) end
  local seen={}; local taps={}
  for f=T0,T1,20 do
    h.at(f,function()
      taps[#taps+1]=h.mem:install_read_tap(0x200000,0x2fffff,"rd"..f,function(off,data,mask) seen[off>>8]=true end)
    end)
  end
  h.at(T1,function()
    print(string.format("3005=%02x",h.mem:read_u8(0x10b005)))
    local f=io.open(os.getenv("OUT"),"w")
    for k,_ in pairs(seen) do f:write(string.format("%06x\n",k<<8)) end
    f:close()
  end)
  h.exit(T1+2)
end

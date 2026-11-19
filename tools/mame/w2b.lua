return function(h)
  local T0=tonumber(os.getenv("T0")); local T1=tonumber(os.getenv("T1"))
  h.hold(700,":AUDIO_COIN","Coin 1",30)
  h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end
  h.p1(1300,"Right",8); h.p1(1350,"A",8)
  h.p1(1800,"Left",400); h.p1(2210,"Right",400)
  local seen={}; local taps={}
  for f=T0,T1,20 do h.at(f,function() taps[#taps+1]=h.mem:install_read_tap(0x260000,0x2fffff,"rd"..f,function(off,data,mask)
      if mask==0xffff then seen[off]=true else if mask&0xff00~=0 then seen[off]=true end if mask&0xff~=0 then seen[off+1]=true end end end) end) end
  h.at(T1,function()
    local f=io.open(os.getenv("OUT"),"w"); for k,_ in pairs(seen) do f:write(string.format("%06x\n",k)) end; f:close()
  end)
  h.exit(T1+2)
end

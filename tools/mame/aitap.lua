-- écrivains de l'entrée du joueur 2 (0x106100/0x106101) pendant un combat contre l'ordinateur ; GAME
return function(h)
  local g=os.getenv("GAME"); local S=tonumber(os.getenv("S") or "1c",16)
  if g=="wh2" then
    h.hold(700,":AUDIO_COIN","Coin 1",30); h.hold(780,":AUDIO_COIN","Coin 1",30)
    h.start1(860,10); h.start1(1000,10)
    for k=0,2 do h.p1(1050+k*30,"A",8) end
    h.p1(1300,"Right",8); h.p1(1350,"A",8)
  else
    for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,S) end) end
    for k=0,8 do h.start1(500+k*60,8) end
    for k=0,6 do h.p1(1100+k*40,"A",8) end
    h.p1(1900,"Right",8); h.p1(1950,"A",8)
  end
  local W={}
  local T=tonumber(os.getenv("T") or "2650")
  h.at(T,function() _G.at=h.mem:install_write_tap(0x106100,0x106101,"ai",function(off,data,mask)
     local k=string.format("%06x",h.cpu.state["CURPC"].value); W[k]=(W[k] or 0)+1 end) end)
  h.at(T+1500,function() for k,v in pairs(W) do print("W "..k.." "..v) end end)
  h.exit(T+1501)
end

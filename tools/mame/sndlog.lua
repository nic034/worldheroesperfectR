-- commandes son (0x320000) de f1500 à f3000 ; GAME, S
return function(h)
  local g=os.getenv("GAME"); local S=tonumber(os.getenv("S") or "0",16)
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
  local L={}
  h.at(1200,function() _G.st=h.mem:install_write_tap(0x320000,0x320001,"snd",function(off,data,mask)
     local v=(off&1)==0 and (data>>8) or (data&0xff)
     L[#L+1]=string.format("f%d:%02x@%06x",h.frame(),v,h.cpu.state["CURPC"].value) end) end)
  h.at(tonumber(os.getenv("END") or "2700"),function() print("SND "..table.concat(L," ")) end)
  h.exit(tonumber(os.getenv("END") or "2700")+1)
end

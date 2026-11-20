-- fin d'un combat DM perdu par le joueur 1 inactif : images toutes les 15 images après la fin du compte (0xFD)
return function(h)
  local g=os.getenv("GAME"); local S=tonumber(os.getenv("S") or "0",16)
  local CNTA
  if g=="wh2" then
    CNTA=0x10c137
    h.hold(700,":AUDIO_COIN","Coin 1",30); h.hold(780,":AUDIO_COIN","Coin 1",30)
    h.start1(860,10); h.start1(1000,10)
    for k=0,2 do h.p1(1050+k*30,"A",8) end
    h.p1(1300,"Right",8); h.p1(1350,"A",8)
  else
    CNTA=0x105f06
    for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,S) end) end
    for k=0,8 do h.start1(500+k*60,8) end
    for k=0,6 do h.p1(1100+k*40,"A",8) end
    h.p1(1900,"Right",8); h.p1(1950,"A",8)
  end
  local t0=nil; local n=0; local last=""
  for f=2000,12000 do h.at(f,function() local m=h.mem
    local c=m:read_u8(CNTA)
    local s=string.format("cnt %02x 3004 %02x",c,m:read_u8(0x10b004))
    if s~=last then print("f"..f.." "..s); last=s end
    if t0==nil and c==0xfd then t0=f end
    if t0 and (f-t0)%15==0 and n<40 then h.m.screens[":screen"]:snapshot("/home/claude/snap/end_"..g.."_"..n..".png"); n=n+1 end
    if n>=40 then h.m:exit() end
  end) end
  h.exit(12000)
end

-- capture autour du premier coup de piège (6050 = 0x98x WHP / 0x41x WH2) ; GAME, S (stage WHP forcé), TAG
return function(h)
  local g=os.getenv("GAME"); local S=tonumber(os.getenv("S") or "0",16); local tag=os.getenv("TAG")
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
  local T=tonumber(os.getenv("T")); local hit=nil; local n=0
  h.p1(T,"Left",420); h.p1(T+430,"Right",900)
  for f=T,T+1400 do h.at(f,function() local m=h.mem
    for _,b in ipairs({0x106050,0x106150}) do
      local v=m:read_u16(b)
      if hit==nil and ((v>=0x980 and v<0x9a0) or (v>=0x410 and v<0x414)) then hit=f; print(string.format("HIT f%d %06x %04x",f,b,v)) end
    end
    if hit and n<8 and (f-hit)%6==0 and f-hit>=-0 then
      h.m.screens[":screen"]:snapshot("/home/claude/snap/ts_"..tag.."_"..n..".png"); n=n+1 end
  end) end
  -- images avant le coup : toutes les 30 images
  for i=0,5 do h.snap(T+200+i*60,"/home/claude/snap/tp_"..tag.."_"..i..".png") end
  h.exit(T+1400)
end

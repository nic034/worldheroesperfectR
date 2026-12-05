return function(h)
  local g=os.getenv("GAME"); local S=tonumber(os.getenv("S"),16); local tag=os.getenv("TAG") or g
  if g=="wh2" then
    h.hold(700,":AUDIO_COIN","Coin 1",30); h.hold(780,":AUDIO_COIN","Coin 1",30)
    h.start1(860,10); h.start1(1000,10)
    for k=0,2 do h.p1(1050+k*30,"A",8) end
    h.p1(1300,"Right",8); h.p1(1350,"A",8)
  elseif h.start_stage then
    h.start_stage(S)
  else
    h.at(400,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,S) end)
    for f=401,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,S) end) end
    for k=0,8 do h.start1(500+k*60,8) end
    for k=0,6 do h.p1(1100+k*40,"A",8) end
    h.p1(1900,"Right",8); h.p1(1950,"A",8)
  end
  local T=tonumber(os.getenv("T"))
  h.p1(T,"Left",420); h.p1(T+430,"Right",900)
  local last=""
  for f=T,T+1340 do h.at(f,function() local m=h.mem
    local s=string.format("stage %02x P1 vie %02x 6050 %04x | P2 vie %02x 6050 %04x",m:read_u8(0x10b005),m:read_u8(0x10600c),m:read_u16(0x106050),m:read_u8(0x10610c),m:read_u16(0x106150))
    if s~=last then print("f"..f.." "..s); last=s end end) end
  for i=0,5 do h.snap(T+400+i*180,"/home/claude/snap/st_"..tag.."_"..i..".png") end
  h.exit(T+1350)
end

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
  local last=""
  for f=1500,2900 do h.at(f,function() local m=h.mem
    local s=string.format("4120 %02x 422f %02x 3057 %02x 4338 %02x 300a %02x 3005 %02x",m:read_u8(0x10c120),m:read_u8(0x10c22f),m:read_u8(0x10b057),m:read_u8(0x10c338),m:read_u8(0x10b00a),m:read_u8(0x10b005))
    if s~=last then print("f"..f.." "..s); last=s end end) end
  h.exit(2900)
end

return function(h)
  h.hold(700,":AUDIO_COIN","Coin 1",30)
  h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end
  h.p1(1300,"Right",8); h.p1(1350,"A",8)
  local ko=nil
  for f=2000,9000 do h.at(f,function()
     if h.mem:read_u8(0x10c137)~=0 then
        local k=f%8
        if k==0 then h.p1(f+1,"Left",3) elseif k==4 then h.p1(f+1,"Right",3) end
        if k%2==0 then h.p1(f+1,"A",1) end
     end end) end
  local last=""; local n=0
  for f=1500,9000 do h.at(f,function() local m=h.mem
    local s=string.format("1P vie %02x chutes %d | 2P vie %02x chutes %d | 41da %02x 4137 %02x 4146 %02x 3004 %02x 4121 %02x",
      m:read_u8(0x10600c),m:read_u8(0x106026),m:read_u8(0x10610c),m:read_u8(0x106126),m:read_u8(0x10c1da),m:read_u8(0x10c137),m:read_u8(0x10c146),m:read_u8(0x10b004),m:read_u8(0x10c121))
    local k=s:gsub("vie %x%x","vie")
    if k~=last then print("f"..f.." "..s); last=k
      if false then end
    end end) end
  h.exit(9000)
end

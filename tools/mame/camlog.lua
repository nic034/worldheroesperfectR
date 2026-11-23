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
  local T=tonumber(os.getenv("T"))
  h.p1(T,"Left",600)
  for f=T,T+600,40 do h.at(f,function() local m=h.mem
    local t={} for a=0x10c100,0x10c10e,2 do t[#t+1]=string.format("%04x",m:read_u16(a)) end
    print(string.format("f%d x %04x/%04x c100: %s  216 %04x",f,m:read_u16(0x100002),m:read_u16(0x100102),table.concat(t," "),m:read_u16(0x108216))) end) end
  h.snap(T+560,"/home/claude/snap/cam_"..g..".png")
  h.exit(T+601)
end

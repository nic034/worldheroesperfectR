-- 1 joueur DM : gagne les combats à la suite (P2 affaibli à chaque début de combat) ; vidage RAM à chaque début de combat
return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  local prev=0xff; local n=0
  for f=2000,30000 do h.at(f,function() local m=h.mem
    local a=m:read_u8(0x10c120)
    if prev==0xff and a==0 and m:read_u8(0x10b004)==2 then
      n=n+1
      local fh=io.open("/tmp/prog_"..n..".bin","wb")
      for x=0x100000,0x10f2ff do fh:write(string.char(m:read_u8(x))) end fh:close()
      print(string.format("FIGHT %d f%d stage %02x p2char %02x",n,f,m:read_u8(0x10b005),m:read_u8(0x106104)))
      h.at(f+15,function() local fh2=io.open("/tmp/progb_"..n..".bin","wb") for x=0x100000,0x10f2ff do fh2:write(string.char(m:read_u8(x))) end fh2:close() end)
      h.at(f+20,function() m:write_u8(0x10610c,2); m:write_u8(0x10600c,0xec); m:write_u8(0x106126,2) end)
      if n>=3 then h.m:exit() end
    end
    prev=a
    local k=f%12
    if k==0 then h.p1(f,"Right",6) elseif k==6 then h.p1(f,"C",3) end
    if f%40==0 and m:read_u8(0x10b004)~=2 then h.p1(f,"A",3) end
  end) end
  h.exit(30000)
end

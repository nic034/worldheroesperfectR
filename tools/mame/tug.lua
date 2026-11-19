return function(h)
  local dm=os.getenv("DM")=="1"
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  if dm then h.p1(1900,"Right",8) end
  h.p1(1950,"A",8)
  for f=2450,4200,9 do h.p1(f,({"A","B","C","D"})[(f//9)%4+1],3) end
  for f=2450,4200,120 do h.p1(f,"Right",50) end
  local last=""
  for f=2300,4200,5 do h.at(f,function() local m=h.mem
     local a,b=m:read_u8(0x10600c),m:read_u8(0x10610c)
     local s=string.format("1P %02x 2P %02x somme %03x chutes %d/%d 41da %02x dmact %02x",a,b,a+b,m:read_u8(0x106026),m:read_u8(0x106126),m:read_u8(0x10c1da),m:read_u8(0x105f02))
     if s~=last then print("f"..f.." "..s); last=s end end) end
  for i=0,5 do h.snap(2600+i*300,"/home/claude/snap/b2/t"..(dm and "d" or "n")..i..".png") end
  h.exit(4200)
end

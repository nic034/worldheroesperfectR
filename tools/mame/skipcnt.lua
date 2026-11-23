return function(h)
  local S=os.getenv("S")
  if S then for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,tonumber(S,16)) end) end end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  for f=2100,3500,6 do h.p1(f,(f//6)%3==0 and "A" or "B",2) end
  for f=2100,3500,90 do h.p1(f,(f//90)%2==0 and "Left" or "Right",40) end
  h.at(3000,function() h.mem:write_u8(0x10600c,2) end)
  local cpu=h.cpu; local ack,wr,fr,maxs=0,0,0,0; local fs=0
  h.at(2200,function()
    _G.a1=h.mem:install_write_tap(0x3c0000,0x3c000d,"k",function(off,data,mask)
      local pc=cpu.state["CURPC"].value
      if pc<0x10ea80 or pc>0x10eb00 then return end
      if (off&0xe)==0xc and data==2 then ack=ack+1 elseif (off&0xe)==0 then wr=wr+1 end end) end)
  local la,lw=0,0
  for f=2201,3500 do h.at(f,function() local s=(ack-la)-(wr-lw); if s>maxs then maxs=s end; if s>0 then fs=fs+1 end; la,lw=ack,wr end) end
  h.at(3500,function() print(string.format("R irq %d ecrites %d sautees %d (%.2f%%) images avec saut %d/1299 max/image %d",ack,wr,ack-wr,100*(ack-wr)/ack,fs,maxs)) end)
  h.exit(3501)
end

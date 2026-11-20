return function(h)
  local S=tonumber(os.getenv("S") or "0",16)
  for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,S) end) end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  local M=h.mem; local v={}; local va,vm=0,1
  h.at(1400,function() _G.vt=M:install_write_tap(0x3c0000,0x3c000f,"vram",function(off,data,mask)
      local r=off&0xe
      if r==0 then va=data elseif r==4 then vm=data elseif r==2 then v[va]=data; va=(va+vm)&0xffff end end) end)
  for _,f in ipairs({2560,2585}) do h.at(f,function()
    local t={}
    for a=0,0x6fff,2 do local tl=v[a]; local at=v[a+1]; if tl and at then t[#t+1]=string.format("%04x/%04x",tl,at) end end
    print("S"..f.." "..table.concat(t," ")) end) end
  h.exit(2590)
end

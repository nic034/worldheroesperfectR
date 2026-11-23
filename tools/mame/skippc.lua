return function(h)
  local S=os.getenv("S")
  for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,tonumber(S,16)) end) end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  for f=2100,3500,6 do h.p1(f,(f//6)%3==0 and "A" or "B",2) end
  for f=2100,3500,90 do h.p1(f,(f//90)%2==0 and "Left" or "Right",40) end
  h.at(3000,function() h.mem:write_u8(0x10600c,2) end)
  local cpu=h.cpu; local cnt={}; local hist={}; local fsk=0
  h.at(2200,function()
    _G.a1=h.mem:install_write_tap(0x3c000c,0x3c000d,"k",function(off,data,mask)
      local pc=cpu.state["CURPC"].value
      if pc<0x10ea80 or pc>0x10eb00 or data~=2 then return end
      local sp=cpu.state["SP"].value; local ipc=h.mem:read_u32(sp+2)
      local skip=(ipc>=0x9900 and ipc<0xeac6) or (ipc>=0xead0 and ipc<0xfb00) or (ipc>=0x139b0 and ipc<0x13a40) or (ipc>=0x45c1c and ipc<0x45c4a) or (ipc>=0x4d7c0 and ipc<0x4d800) or (ipc>=0x208b00 and ipc<0x20a600) or (ipc>=0x230000 and ipc<0x230030) or (ipc>=0x2f8900 and ipc<0x2f8de0)
      if skip then local k=string.format("%05x",ipc&0xffff00); cnt[k]=(cnt[k] or 0)+1; fsk=fsk+1 end end) end)
  for f=2201,3500 do h.at(f,function() local b=fsk==0 and 0 or (fsk<5 and 1 or (fsk<20 and 2 or 3)); hist[b]=(hist[b] or 0)+1; fsk=0 end) end
  h.at(3500,function() local t={} for k,n in pairs(cnt) do t[#t+1]={k,n} end table.sort(t,function(a,b) return a[2]>b[2] end)
    for i=1,math.min(25,#t) do print("K "..t[i][1].." "..t[i][2]) end
    print(string.format("H 0:%d 1-4:%d 5-19:%d 20+:%d",hist[0] or 0,hist[1] or 0,hist[2] or 0,hist[3] or 0)) end)
  h.exit(3501)
end

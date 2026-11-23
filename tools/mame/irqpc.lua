return function(h)
  local S=os.getenv("S")
  if S then for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,tonumber(S,16)) end) end end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  for f=2100,3500,6 do h.p1(f,(f//6)%3==0 and "A" or "B",2) end
  for f=2100,3500,90 do h.p1(f,(f//90)%2==0 and "Left" or "Right",40) end
  local cpu=manager.machine.devices[":maincpu"]
  local cnt={}; local tot=0
  h.at(2200,function() _G.vt3=h.mem:install_write_tap(0x3c000c,0x3c000d,"ack",function(off,data,mask)
    if data~=2 then return end
    local pc=cpu.state["CURPC"].value
    if pc<0x10e000 then return end
    local sp=cpu.state["SP"].value
    local ipc=h.mem:read_u32(sp+2)
    local k=string.format("%05x",ipc & 0xfffff0)
    cnt[k]=(cnt[k] or 0)+1; tot=tot+1 end) end)
  h.at(3500,function() local t={} for k,n in pairs(cnt) do t[#t+1]={k,n} end table.sort(t,function(a,b) return a[2]>b[2] end)
    print("TOT "..tot) for i=1,math.min(40,#t) do print("I "..t[i][1].." "..t[i][2]) end end)
  h.exit(3501)
end

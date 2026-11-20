return function(h)
  local mode=os.getenv("MODE")
  local M=h.mem; local vaddr,vmod=0,1; local used={}
  if mode~="att" then
    for k=0,8 do h.start1(500+k*60,8) end
    for k=0,6 do h.p1(1100+k*40,"A",8) end
    if mode=="dm" then h.p1(1900,"Right",8) end
    h.p1(1950,"A",8)
    for f=2450,9000,9 do h.p1(f,({"A","B","C","D"})[(f//9)%4+1],3) end
  end
  h.at(300,function()
    _G.vt=M:install_write_tap(0x3c0000,0x3c000f,"vram",function(off,data,mask)
      local r=off&0xe
      if r==0 then vaddr=data elseif r==4 then vmod=data
      elseif r==2 then
        if vaddr>=0x7000 and vaddr<0x7500 then used[data&0xfff]=true end
        vaddr=(vaddr+vmod)&0xffff end
    end)
  end)
  local T=tonumber(os.getenv("T"))
  h.at(T,function() local f=io.open(os.getenv("OUT"),"w") for k,_ in pairs(used) do f:write(string.format("%03x\n",k)) end f:close() end)
  h.exit(T+2)
end

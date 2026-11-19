return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  local M=h.mem; local vaddr,vmod=0,1; local v={}
  h.at(2,function()
    _G.vt=M:install_write_tap(0x3c0000,0x3c000f,"vram",function(off,data,mask)
      local r=off&0xe
      if r==0 then vaddr=data elseif r==4 then vmod=data
      elseif r==2 then v[vaddr]=data; vaddr=(vaddr+vmod)&0xffff end
    end)
  end)
  h.at(tonumber(os.getenv("F")),function() local f=io.open(os.getenv("OUT"),"w") for a,d in pairs(v) do f:write(string.format("%04x %04x\n",a,d)) end f:close() end)
  h.snap(tonumber(os.getenv("F")),"/home/claude/snap/dmv.png")
  h.exit(tonumber(os.getenv("F"))+2)
end

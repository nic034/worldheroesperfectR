return function(h)
  h.hold(700,":AUDIO_COIN","Coin 1",30)
  h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end
  h.p1(1300,"Right",8); h.p1(1350,"A",8)
  local M=h.mem; local vaddr,vmod=0,1; local v={}
  h.at(2,function()
    _G.vt=M:install_write_tap(0x3c0000,0x3c000f,"vram",function(off,data,mask)
      local r=off&0xe
      if r==0 then vaddr=data elseif r==4 then vmod=data
      elseif r==2 then v[vaddr]=data; vaddr=(vaddr+vmod)&0xffff end
    end)
  end)
  h.at(2400,function() local f=io.open(os.getenv("OUT"),"w") for a,d in pairs(v) do f:write(string.format("%04x %04x\n",a,d)) end f:close() end)
  h.snap(2400,"/home/claude/snap/w2v.png")
  h.exit(2402)
end

return function(h)
  h.hold(700,":AUDIO_COIN","Coin 1",30)
  h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end
  h.p1(1300,"Right",8); h.p1(1350,"A",8)
  h.p1(1700,"Left",500); h.p1(2210,"Right",700); h.p1(2920,"Left",400)
  for f=1700,3400,9 do h.p1(f,({"A","B","C","D"})[(f%4)+1],3) end
  local M=h.mem; local vaddr,vmod=0,1; local seen={}
  h.at(1400,function()
    _G.vt=M:install_write_tap(0x3c0000,0x3c000f,"vram",function(off,data,mask)
      local r=off&0xe
      if r==0 then vaddr=data elseif r==4 then vmod=data
      elseif r==2 then
        if vaddr<0x7000 and (vaddr&1)==1 then seen[((vaddr>>6)<<8)|(data>>8)]=true end
        vaddr=(vaddr+vmod)&0xffff end
    end)
  end)
  h.at(3400,function() local f=io.open(os.getenv("OUT"),"w") for k,_ in pairs(seen) do f:write(string.format("%d %d\n",k>>8,k&0xff)) end f:close() end)
  h.exit(3402)
end

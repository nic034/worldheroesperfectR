return function(h)
  h.hold(700,":AUDIO_COIN","Coin 1",30)
  h.start1(800,10); h.start1(900,10)
  for k=0,4 do h.p1(1000+k*40,"A",8) end
  -- mash buttons for specials
  for f=1800,4800,7 do h.p1(f,({"A","B","C","D"})[(f%4)+1],3) end
  for f=1800,4800,90 do h.p1(f,(f%180==0) and "Left" or "Right",40) end
  local M=h.mem; local vaddr,vmod=0,1; local seen={}
  h.at(1650,function()
    _G.vt=M:install_write_tap(0x3c0000,0x3c000f,"vram",function(off,data,mask)
      local r=off&0xe
      if r==0 then vaddr=data elseif r==4 then vmod=data
      elseif r==2 then
        if vaddr<0x7000 and (vaddr&1)==1 then local k=((vaddr>>6)<<8)|(data>>8); seen[k]=true end
        vaddr=(vaddr+vmod)&0xffff end
    end)
  end)
  h.at(4800,function() local f=io.open(os.getenv("OUT"),"w") for k,_ in pairs(seen) do f:write(string.format("%d %d\n",k>>8,k&0xff)) end f:close() end)
  h.exit(4802)
end

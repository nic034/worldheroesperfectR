return function(h)
  local dm=os.getenv("DM")=="1"
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  if dm then h.p1(1900,"Right",8) end
  h.p1(1950,"A",8)
  for f=2450,4800,9 do h.p1(f,({"A","B","C","D"})[(f//9)%4+1],3) end
  local M=h.mem; local vaddr,vmod=0,1; local fixp={}; local sprp={}
  h.at(2300,function()
    _G.vt=M:install_write_tap(0x3c0000,0x3c000f,"vram",function(off,data,mask)
      local r=off&0xe
      if r==0 then vaddr=data elseif r==4 then vmod=data
      elseif r==2 then
        if vaddr>=0x7000 and vaddr<0x7500 then fixp[data>>12]=(fixp[data>>12] or 0)+1 end
        if vaddr<0x7000 and (vaddr&1)==1 and (data>>8)<16 then sprp[data>>8]=(sprp[data>>8] or 0)+1 end
        vaddr=(vaddr+vmod)&0xffff end
    end)
  end)
  h.at(4800,function() local s="FIX:" for k=0,15 do if fixp[k] then s=s.." "..k.."("..fixp[k]..")" end end print(s)
    s="SPR<16:" for k=0,15 do if sprp[k] then s=s.." "..k.."("..sprp[k]..")" end end print(s) end)
  h.exit(4802)
end

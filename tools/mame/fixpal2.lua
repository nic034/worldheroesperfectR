return function(h)
  local M=h.mem; local vaddr,vmod=0,1; local fixp={}; local sprp={}
  h.at(300,function()
    _G.vt=M:install_write_tap(0x3c0000,0x3c000f,"vram",function(off,data,mask)
      local r=off&0xe
      if r==0 then vaddr=data elseif r==4 then vmod=data
      elseif r==2 then
        if vaddr>=0x7000 and vaddr<0x7500 then fixp[data>>12]=(fixp[data>>12] or 0)+1 end
        if vaddr<0x7000 and (vaddr&1)==1 and (data>>8)<16 then sprp[data>>8]=(sprp[data>>8] or 0)+1 end
        vaddr=(vaddr+vmod)&0xffff end
    end)
  end)
  local T=tonumber(os.getenv("T") or "40000")
  h.at(T,function() local s="FIX:" for k=0,15 do if fixp[k] then s=s.." "..k.."("..fixp[k]..")" end end print(s)
    s="SPR<16:" for k=0,15 do if sprp[k] then s=s.." "..k.."("..sprp[k]..")" end end print(s) end)
  for i=0,7 do h.snap(2000+i*(T-2000)//8,"/home/claude/snap/att"..i..".png") end
  h.exit(T+2)
end

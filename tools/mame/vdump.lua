local base=dofile("scripts/stg.lua")
return function(h)
  local V=os.getenv("V"); local T=tonumber(os.getenv("DT") or "3000")
  if V then h.at(10,function() h.m.debugger:command("bpset 2f8e70,1,{d0="..V.."; g}") ; h.m.debugger:command("g") end) end
  local v={}; local va,vm=0,1
  h.at(2,function() _G.vt=h.mem:install_write_tap(0x3c0000,0x3c000f,"vram",function(off,data,mask)
      local r=off&0xe
      if r==0 then va=data elseif r==4 then vm=data elseif r==2 then v[va]=data; va=(va+vm)&0xffff end end) end)
  h.at(T,function()
    local f=io.open(os.getenv("OUT"),"w")
    for s=0,380 do
      local y=v[0x8200+s] or -1; local x=v[0x8400+s] or -1; local z=v[0x8000+s] or -1
      local t={} for r=0,31 do local tl=v[s*64+r*2]; local at=v[s*64+r*2+1]; t[#t+1]=string.format("%04x:%04x",tl or 0xdead,at or 0xdead) end
      f:write(string.format("%3d z%04x y%04x x%04x %s\n",s,z,y,x,table.concat(t," ")))
    end
    local p={} for pal=0,255 do local nz=0 for c=1,15 do if h.mem:read_u16(0x400000+pal*32+c*2)&0x7fff~=0 then nz=nz+1 end end p[#p+1]=string.format("%02x:%d",pal,nz) end
    f:write("PAL "..table.concat(p," ").."\n")
    f:close()
    local g=io.open(os.getenv("OUT")..".pal","wb"); for a=0x400000,0x401fff do g:write(string.char(h.mem:read_u8(a))) end; g:close()
    h.snap(T,"/home/claude/snap/vd_"..(V or "n")..".png")
  end)
  base(h)
end

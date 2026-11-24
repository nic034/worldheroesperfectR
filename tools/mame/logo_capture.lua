-- Captures du logo WHP pour tools/art : carte (palette, index) rendue par MAME, palettes d'origine.
return function(h)
  local out=os.getenv("OUT")
  local function shot(F,tag,pals)
    local saved
    h.at(F-4,function()
      saved={} local f=io.open(out.."/"..tag.."_pal.bin","wb")
      for a=0x400000,0x401ffe,2 do local v=h.mem:read_u16(a); saved[a]=v; f:write(string.char(v>>8,v&0xff)) end; f:close() end)
    for f=F-3,F do h.at(f,function()
      for p=0,255 do for c=0,15 do
        local v=0x0fff
        if pals[p] then v=(c<<8)|pals[p] end
        h.mem:write_u16(0x400000+p*32+c*2,v) end end
      h.mem:write_u16(0x401ffe,0x0fff) end) end
    h.snap(F+1,out.."/"..tag.."_idx.png")
    h.at(F+2,function() for a,v in pairs(saved) do h.mem:write_u16(a,v) end end)
  end
  local FT=tonumber(os.getenv("FT") or "2680"); local FD=tonumber(os.getenv("FD") or "2960")
  shot(FT,"title",{[0x4f]=0x00f0,[0xfb]=0x000f})
  shot(FD,"demo",{[0x4f]=0x00f0,[0x4d]=0x000f})
  h.exit(FD+3)
end

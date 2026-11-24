local base=dofile(os.getenv("WHPR_SCEN") or "scripts/stg.lua")
return function(h)
  local mn,mx=0,0; local a=tonumber(os.getenv("CAMA") or "0x10b014")
  local T=tonumber(os.getenv("T"))
  for f=T,T+1340 do h.at(f,function() local v=h.mem:read_u16(a); if v>=0x8000 then v=v-0x10000 end; if v<mn then mn=v end; if v>mx then mx=v end end) end
  h.at(T+1345,function() print(string.format("CAM min %d max %d",mn,mx)) end)
  base(h)
end

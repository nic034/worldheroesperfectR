local base=dofile("scripts/stg.lua")
return function(h)
  local V=os.getenv("V")
  h.at(10,function() h.m.debugger:command("bpset 2f8e70,1,{d0="..V.."; printf \"VAR %x\",d0; g}") ; h.m.debugger:command("g") end)
  base(h)
end

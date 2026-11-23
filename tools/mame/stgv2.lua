local base=dofile("scripts/stg.lua")
return function(h)
  local V=os.getenv("V")
  h.at(10,function() h.m.debugger:command("bpset 10f24,1,{d0="..V.."; g}") ; h.m.debugger:command("g") end)
  base(h)
end

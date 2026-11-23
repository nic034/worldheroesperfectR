local base=dofile("scripts/stg.lua")
return function(h)
  local V=os.getenv("V"); local P=tonumber(os.getenv("P"),16)
  h.at(10,function() h.m.debugger:command("bpset 2f8e70,1,{d0="..V.."; g}") ; h.m.debugger:command("g") end)
  h.at(2999,function() h.snap(2999,"/home/claude/snap/pp_a.png") end)
  h.at(3000,function() for c=1,15 do h.mem:write_u16(0x400000+P*32+c*2,0x0f00) end end)
  h.at(3001,function() for c=1,15 do h.mem:write_u16(0x400000+P*32+c*2,0x0f00) end end) h.snap(3002,"/home/claude/snap/pp_b.png")
  base(h)
end

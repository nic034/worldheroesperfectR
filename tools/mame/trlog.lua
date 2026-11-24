local base=dofile(os.getenv("WHPR_SCEN"))
return function(h)
  h.at(10,function()
    h.m.debugger:command("bpset 2f9892,1,{printf \"TH ret=%x a5x=%04x a5y=%04x a0=%x p1x=%04x p2x=%04x c10=%04x c14=%04x\",d@a7,w@(a5+2),w@a5,a0,w@100002,w@100102,w@10b010,w@10b014; g}")
    h.m.debugger:command("g") end)
  h.at(2800,function() local L=manager.machine.debugger.consolelog; for i=1,#L do print('CL '..L[i]) end end)
  base(h)
end

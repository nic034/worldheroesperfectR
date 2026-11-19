return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  h.at(2370,function() h.m.debugger:command("trace /tmp/tr8.txt,maincpu,noloop") end)
  h.at(2400,function() h.m.debugger:command("trace off") end)
  h.exit(2402)
end

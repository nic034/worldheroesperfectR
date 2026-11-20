return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  for f=2450,4300,9 do h.p1(f,({"A","B","C","D"})[(f//9)%4+1],3) end
  for f=2450,4300,120 do h.p1(f,"Right",50) end
  h.exit(4300)
end

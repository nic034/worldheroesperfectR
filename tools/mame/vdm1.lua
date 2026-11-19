return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  h.p1(2500,"Left",200); h.p1(2720,"Right",300)
  for f=2500,3500,11 do h.p1(f,({"A","B","C","D"})[(f%4)+1],3) end
  h.exit(3500)
end

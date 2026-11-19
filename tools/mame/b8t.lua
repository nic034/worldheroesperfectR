return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  for i=0,5 do h.snap(2380+i*20,"/home/claude/snap/s8/t"..i..".png") end
  h.exit(2490)
end

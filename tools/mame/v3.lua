return function(h)
  h.start1(2720,8)
  for k=0,6 do h.p1(2840+k*40,"A",8) end
  local F=nil
  h.at(5,function()
    _G.bt=h.mem:install_write_tap(0x2ffff0,0x2fffff,"bank",function(off,data,mask)
      if data==1 and not F then F=h.frame(); print("MS start",F)
        h.p1(F+130,"Right",8); h.p1(F+200,"Left",8); h.p1(F+270,"Right",8); h.p1(F+350,"A",8)
      end
      if data==0 and F then print("MS end",h.frame()) end
    end)
  end)
  h.exit(4100)
end

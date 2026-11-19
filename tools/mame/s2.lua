return function(h)
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1530,"Right",8); h.p1(1600,"Left",8); h.p1(1670,"Right",8); h.p1(1750,"A",8)
  local io=h.m.devices[":audiocpu"].spaces["io"]
  local regB=0; local lo={}; local cnt=0
  h.at(1400,function()
    _G.st=h.mem:install_write_tap(0x320000,0x320001,"snd",function(off,data,mask)
      if h.frame()<2100 then print(string.format("f%d 68k->Z80 %02x",h.frame(),(data>>8)&0xff)) end end)
    _G.it=io:install_write_tap(0x0000,0xffff,"ym",function(off,data,mask)
      local p=(off&0xff)-4
      if p==2 then regB=data elseif p==3 then
        if regB>=0x10 and regB<=0x15 then lo[regB-0x10]=data
        elseif regB>=0x18 and regB<=0x1d then
          local a=((data<<8)|(lo[regB-0x18] or 0))*256
          if h.frame()>1780 and h.frame()<1830 then cnt=cnt+1 print(string.format("f%d ADPCMA ch%d start %06x",h.frame(),regB-0x18,a)) end
        end
      end
    end)
  end)
  h.exit(2100)
end

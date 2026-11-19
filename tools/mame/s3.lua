return function(h)
  h.hold(700,":AUDIO_COIN","Coin 1",30); h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end
  h.p1(1180,"Right",6); h.p1(1200,"A",8)
  local io=h.m.devices[":audiocpu"].spaces["io"]
  local regB=0; local lo={}; local cnt=0
  h.at(1100,function()
    _G.st=h.mem:install_write_tap(0x320000,0x320001,"snd",function(off,data,mask) print(string.format("f%d 68k->Z80 %02x",h.frame(),(data>>8)&0xff)) end)
    _G.it=io:install_write_tap(0x0000,0xffff,"ym",function(off,data,mask)
      local p=off&0xff
      if p==6 then regB=data elseif p==7 then
        if regB>=0x10 and regB<=0x15 then lo[regB-0x10]=data
        elseif regB>=0x18 and regB<=0x1d then
          local a=((data<<8)|(lo[regB-0x18] or 0))*256
          if cnt<30 then cnt=cnt+1 print(string.format("f%d ADPCMA ch%d start %06x",h.frame(),regB-0x18,a)) end
        end end
    end)
  end)
  h.exit(1300)
end

-- Compare observed ring tile/palette combinations, independent of camera position.
-- Reference WH2 uses a test-only stage-forced ROM; WHP R uses stage 1B.
return function(h)
 local g=assert(os.getenv('GAME'));local T=tonumber(assert(os.getenv('T')));local N=tonumber(os.getenv('N') or '2000');local out=assert(io.open(assert(os.getenv('OUT')),'w'))
 local m=h.mem;local v=emu.item(h.m.devices[':spritegen'].items['0/m_videoram']);local auto=emu.item(h.m.devices[':spritegen'].items['0/m_auto_animation_counter']);local seen={};local bad=0;local frames=0
 if g=='wh2' then h.coin(700);h.coin(780);h.start1(860,10);h.start1(1000,10);for k=0,2 do h.p1(1050+k*30,'A',8) end;h.p1(1300,'Right',8);h.p1(1350,'A',8)
 else for f=400,2400,50 do h.at(f,function() m:write_u8(0x105f7e,0xa5);m:write_u8(0x105f7f,0x1b) end) end;for k=0,8 do h.start1(500+k*60,8) end;for k=0,6 do h.p1(1100+k*40,'A',8) end;h.p1(1520,'Right',8);h.p1(1570,'A',8) end
 local f=T+2;local dir='Left';while f<T+N do h.p1(f,dir,400);for j=f+60,f+380,90 do h.p1(j,'Up',6) end;f=f+430;dir=dir=='Left' and 'Right' or 'Left' end
 out:write('tile\tflip\tpalette\tcolors\n')
 emu.register_frame_done(function()
  local f=h.frame();if f<T or f>=T+N then return end;if f%3~=0 then return end
  if m:read_u8(0x10b005)~=(g=='wh2' and 0x1a or 0x1b) then bad=bad+1;return end
  frames=frames+1;local rows=0;local pal={}
  for sl=1,81 do local sy=v:read(0x8200+sl);if (sy&64)==0 then rows=sy&63 end
   if (sl<=21 or sl>=50) then for r=0,math.min(rows,32)-1 do
    local tile=v:read(sl*64+2*r);local at=v:read(sl*64+2*r+1);tile=tile|(((at>>4)&15)<<16)
    if (at&8)~=0 then tile=(tile&~7)|(auto:read(0)&7) elseif (at&4)~=0 then tile=(tile&~3)|(auto:read(0)&3) end
    if g~='wh2' then if tile>=0x40000 then tile=tile-0x40000 else tile=-1 end end
    if tile>=0 and tile<0x18000 then local p=at>>8;local flip=at&3
      if not pal[p] then local a={};for i=1,15 do a[#a+1]=string.format('%04x',m:read_u16(0x400000+p*32+i*2)) end;pal[p]=table.concat(a) end
      local key=string.format('%05x\t%d\t%02x\t%s',tile,flip,p,pal[p]);if not seen[key] then seen[key]=true;out:write(key,'\n') end
    end
   end end
  end
 end)
 h.at(T+N+1,function() out:close();local n=0;for _ in pairs(seen) do n=n+1 end;print(string.format('RING frames=%d wrongstage=%d combos=%d',frames,bad,n));h.m:exit() end)
end

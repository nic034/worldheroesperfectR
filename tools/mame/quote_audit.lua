-- Visual result-text capture: compare NORMAL (original WHP and mod) with DM.
-- Accelerate enemy KO after 450 active frames, never change graphics memory.
return function(h)
 local mode=assert(os.getenv('MODE'));local out=assert(os.getenv('OUT'));local limit=tonumber(os.getenv('LIMIT') or '14500');local m=h.mem;local v=emu.item(h.m.devices[':spritegen'].items['0/m_videoram']);local joy=h.J1();local f0=0;local active=0;local rounds=0;local accelerated=false;local prev=false;local captures=0;local results=0;local lastres=-10000;local laststate=-1;local laststop=-1;local trace=assert(io.open(out..'/states.tsv','w'))
 local function set(k,b) joy['P1 '..k]:set_value(b and 1 or 0) end
 local function release() for _,k in ipairs({'Left','Right','Up','A','B','C','D'}) do set(k,false) end end
 for k=0,8 do h.start1(500+k*60,8) end;for k=0,6 do h.p1(1100+k*40,'A',8) end
 if mode=='dm' then for f=400,2400,50 do h.at(f,function() m:write_u8(0x105f7e,0xa5);m:write_u8(0x105f7f,0x1b) end) end;h.p1(1520,'Right',8);h.p1(1570,'A',8)
 elseif mode=='normal' then h.p1(1570,'A',8) end
 trace:write('frame\tstate\tstop\tresult\tplayers\tstage\n')
 emu.register_frame_done(function()
  local f=h.frame();if f>=limit then release();trace:close();print(string.format('QUOTE mode=%s rounds=%d results=%d captures=%d',mode,rounds,results,captures));h.m:exit();return end
  if f<1650 then return end
  local st=m:read_u8(0x10b004);local stop=m:read_u8(0x10c120);local res=m:read_u8(0x10c1da);local fight=st==2 and stop==0 and m:read_u8(0x10b408)==1
  if st~=laststate or stop~=laststop then trace:write(string.format('%d\t%02x\t%02x\t%02x\t%02x\t%02x\n',f,st,stop,res,m:read_u8(0x10b408),m:read_u8(0x10b005)));laststate=st;laststop=stop end
  if fight and not prev then rounds=rounds+1;active=0;accelerated=false;print('ROUND',f,rounds) end
  if fight then
   active=active+1;local x=m:read_u16(0x100002);local x2=m:read_u16(0x100102);set('Left',x>x2+0x1000);set('Right',x+0x1000<x2);set('Up',f%113<7);set('A',f%11<4);set('B',f%17<4);set('C',f%19<5);set('D',f%37<4)
   if active>=450 and not accelerated then local life=m:read_u8(0x10610c);if life>2 and life<255 then m:write_u8(0x10610c,2);m:write_u8(0x106126,2);accelerated=true;print('ACCEL',f) end end
  else release();if f-lastres>1300 and st~=2 and f%90<5 then set('A',true) end end
  if prev and not fight and res>=2 and f-lastres>150 then lastres=f;results=results+1;print('RESULT',f,res) end
  -- Independent of exact result-state layout: captures all stopped/transition frames following combat.
  if not fight and rounds>0 and f%10==0 and f0+1700>=f and captures<550 then
   captures=captures+1;h.m.screens[':screen']:snapshot(string.format('%s/f%05d.png',out,f))
  end
  if fight then f0=f end;prev=fight
 end)
end

-- Multi-match 1P vs CPU with optional accelerated KO coverage.
return function(h)
 local m=h.mem; local stage=tonumber(os.getenv('S') or '1b',16)
 local out=assert(os.getenv('OUT')); local force=os.getenv('ACCEL')=='1'; local limit=tonumber(os.getenv('LIMIT') or '12000')
 local v=emu.item(h.m.devices[':spritegen'].items['0/m_videoram'])
 local joy=h.J1(); local matches,results,counts,active=0,0,0,0; local lastcombat=false; local seenintro=false; local lastcnt=-1; local lastdigit=-1; local lastresult=false; local previous=nil; local blank=0; local onepbad=0; local start=0; local accelerated=false; local fightframes=0; local resultframe=-10000
 local function snap(f,tag) h.m.screens[':screen']:snapshot(string.format('%s/%s_%05d.png',out,tag,f)) end
 for k=0,8 do h.start1(500+k*60,8) end
 for k=0,6 do h.p1(1100+k*40,'A',8) end
 for f=400,2400,50 do h.at(f,function() m:write_u8(0x105f7e,0xa5); m:write_u8(0x105f7f,stage) end) end
 h.p1(1520,'Right',8); h.p1(1570,'A',8)
 local function release() for _,k in ipairs({'Left','Right','Up','A','B','C','D'}) do joy['P1 '..k]:set_value(0) end end
 emu.register_frame_done(function()
  local f=h.frame(); if f>=limit then
   release();print(string.format('SOLO_RESULT stage=%02x matches=%d results=%d counts=%d active=%d blank=%d onepbad=%d accelerated=%s',stage,matches,results,counts,active,blank,onepbad,tostring(force)));h.m:exit();return end
  if f<2100 then return end
  local dm=m:read_u8(0x105f02); local state=m:read_u8(0x10b004); local stop=m:read_u8(0x10c120); local cnt=m:read_u8(0x105f06); local digit=m:read_u8(0x105f0a)
  local combat=dm>=2 and dm<=7 and state==2
  if not combat then previous=nil;lastcombat=false;seenintro=false;release(); if f-resultframe>1000 and f%60<6 then joy['P1 A']:set_value(1) end;return end
  if not lastcombat then lastcombat=true;seenintro=false;start=f;accelerated=false;fightframes=0;lastcnt=-1;lastdigit=-1;lastresult=false end
  if stop~=0 then seenintro=true end
  if seenintro and stop==0 and start~=0 then
   matches=matches+1;print(string.format('MATCH f%d stage=%02x players=%d',f,m:read_u8(0x10b005),m:read_u8(0x10b408)));snap(f,'match');start=0
  end
  if m:read_u8(0x10b408)~=1 then onepbad=onepbad+1 end
  if stop==0 and start==0 and not lastresult then
   active=active+1;fightframes=fightframes+1
   local n=0;for sl=1,81 do if (v:read(0x8200+sl)&0x3f)~=0 then n=n+1 end end
   if previous and previous>20 and n<previous//2 then blank=blank+1; if blank<=12 then print('BLANK_CANDIDATE',f,previous,n);snap(f,'blank') end end; previous=n
   local x=m:read_u16(0x100002);local x2=m:read_u16(0x100102)
   joy['P1 Left']:set_value(x>x2+0x1000 and 1 or 0); joy['P1 Right']:set_value(x+0x1000<x2 and 1 or 0)
   joy['P1 Up']:set_value(f%113<7 and 1 or 0);joy['P1 A']:set_value(f%11<4 and 1 or 0);joy['P1 B']:set_value(f%17<4 and 1 or 0);joy['P1 C']:set_value(f%19<5 and 1 or 0);joy['P1 D']:set_value(f%37<4 and 1 or 0)
   if f%300==0 then snap(f,'fight') end
   if force and not accelerated and fightframes>=450 and m:read_u8(0x10610c)>2 and m:read_u8(0x10610c)<0xff then
    m:write_u8(0x10610c,2);m:write_u8(0x106126,2);accelerated=true;print('ACCEL',f)
   end
  else release(); if cnt==0xfe and (m:read_u8(0x10600c)==0xff) then joy['P1 A']:set_value(f%5<2 and 1 or 0);joy['P1 B']:set_value(f%7<2 and 1 or 0) end end
  if cnt==0xfe then if lastcnt~=0xfe then counts=counts+1;print('COUNT',f,digit) end;if digit~=lastdigit then local d=digit;h.at(f+12,function() snap(h.frame(),'count'..d) end);lastdigit=digit end end
  lastcnt=cnt
  local res=m:read_u8(0x10c1da)
  if res>=3 and res<=5 and start==0 and not lastresult then lastresult=true;resultframe=f;results=results+1;print('RESULT',f,res,m:read_u8(0x10c130));snap(f,'result');for j=15,1080,15 do h.at(f+j,function() snap(h.frame(),'victory') end) end end
 end)
end

-- Two-player frame-data diagnostic. The fixture changes selection only, not physics/life/stun.
return function(h)
 local m=h.mem;local cpu=h.cpu;local taps={};_G.looptaps=taps
 local char=assert(tonumber(os.getenv('WHPR_CHAR') or '9'));local target=assert(tonumber(os.getenv('WHPR_TARGET') or '2'));local ref=os.getenv('REF')=='1';local dm=os.getenv('WHPR_MODE')=='dm';local style=os.getenv('WHPR_STYLE') or 'ryoko';local period=tonumber(os.getenv('WHPR_PERIOD') or '28');local selector,start;local j1,j2=h.J1(),h.J2();local out=assert(io.open(assert(os.getenv('OUT'))..'/frames.csv','w'));local hits=0;local guards=0;local lastdmg=-1;local maxgap=0;local afterhit=-100;local hitcode=0
 local function pc()return cpu.state.CURPC.value end
 for p=0,1 do local a=0x106004+0x100*p;taps[#taps+1]=m:install_write_tap(a,a+1,'char'..p,function(_,d,mask)if mask&0xff00~=0 and pc()==0x1d7b4+6*p then local id=p==0 and char or target;print('FIXTURE_CHAR',h.frame(),p+1,id);return (d&255)|(id<<8) end end)end
 if not ref then taps[#taps+1]=m:install_write_tap(0x10e204,0x10e205,'select',function()if not selector and pc()==0x24220a then selector=h.frame();if dm and os.getenv('STAGE') then m:write_u8(0x105f7e,0xa5);m:write_u8(0x105f7f,tonumber(os.getenv('STAGE'),16));print('FIXTURE_STAGE',os.getenv('STAGE'))end;if dm then h.p1(selector+60,'Right',8);h.p2(selector+70,'Right',8)end;h.p1(selector+100,'A',8);h.p2(selector+120,'A',8)end end)end
 if not h.aes then h.coin(480);h.coin(520);h.coin(560);h.coin(600) end
 for k=0,8 do h.start1(500+k*60,8)end;h.start2(1000,8);h.start2(1060,8)
 for k=0,30 do local f=1100+k*40;h.at(f,function()if not selector and not start then h.p1(f+1,'A',8)end end);h.at(f+20,function()if not selector and not start then h.p2(f+21,'A',8)end end)end
 local function set(j,p,k,b)j['P'..p..' '..k]:set_value(b and 1 or 0)end
 local function signed(x)return x>=0x8000 and x-65536 or x end
 local function st(p)local a=0x100000+p*256;return(m:read_u16(a+0x60da)-m:read_u16(a+0x64))&65535 end
 taps[#taps+1]=m:install_write_tap(0x10610c,0x10610d,'damage',function(_,d,mask)if start and mask&0xff00~=0 then local old=m:read_u8(0x10610c);local new=d>>8;if new<old or new==255 then hits=hits+1;if m:read_u8(0x1061d6)&0x80~=0 then guards=guards+1 end;local t=h.frame()-start;print(string.format('HIT t=%d code=%04x life=%d->%d state=%x flags=%x gap=%d pc=%x',t,m:read_u16(0x106150),old,new,st(1),m:read_u8(0x1061d6),lastdmg>=0 and t-lastdmg or 0,pc()));lastdmg=t;afterhit=t;hitcode=m:read_u16(0x106150) end end end)
 out:write('t,st1,st2,atk1,atk2,life1,life2,stun1,stun2,hitstop1,hitstop2,flags1,flags2,x1,x2,y1,y2,input1,input2,hero1,dizzy2\n')
 emu.register_frame_done(function()local f=h.frame();if f>=6500 or(start and f-start>=900)then out:close();print('LOOP_RESULT',start or 0,char,style,period,hits,guards);h.m:exit();return end
 if not start then if (ref or selector)and m:read_u8(0x10b408)==3 and m:read_u8(0x10b004)==2 and m:read_u8(0x10c120)==0 and m:read_u8(0x106004)==char and m:read_u8(0x106104)==target and ((not dm and m:read_u8(0x10c109)==0x99) or (dm and m:read_u8(0x105f02)>=2 and m:read_u8(0x10600c)>0 and m:read_u8(0x10600c)<255)) then start=f;h.m.screens[':screen']:snapshot(assert(os.getenv('OUT'))..'/fight.png');print('FIGHT',f,char,target,style,period)end;return end
 local t=f-start;if t==200 then h.m.screens[':screen']:snapshot(assert(os.getenv('OUT'))..'/move.png') end;local x1,x2=m:read_u16(0x100002),m:read_u16(0x100102);local dx=signed((x2-x1)&65535);local right=dx>0;local s1,s2=st(0),st(1)
 out:write(table.concat({t,s1,s2,m:read_u16(0x1060f8),m:read_u16(0x1061f8),m:read_u8(0x10600c),m:read_u8(0x10610c),m:read_u16(0x106068),m:read_u16(0x106168),m:read_u8(0x106045)&127,m:read_u8(0x106145)&127,m:read_u8(0x1060d6),m:read_u8(0x1061d6),x1,x2,m:read_u16(0x100000),m:read_u16(0x100100),m:read_u8(0x106000),m:read_u8(0x106100),m:read_u8(0x106a18),m:read_u8(0x106135)},',')..'\n')
 -- Move both right to a corner before executing a scripted loop.
 for _,k in ipairs({'Left','Right','Up','Down','A','B','C','D'})do set(j1,1,k,false);set(j2,2,k,false)end
 if t<160 then set(j1,1,'Right',true);set(j2,2,'Right',true);return end
 if t<185 then return end
 if os.getenv('WHPR_DUCK')=='1' then set(j2,2,'Down',true)end
 local r=(t-185)%period
 local fwd=right and 'Right' or 'Left';local back=right and 'Left' or 'Right'
 if os.getenv('ESCAPE')=='1' and hits>0 then set(j2,2,right and 'Right' or 'Left',true);set(j2,2,'Down',true) end
 if style=='ryoko' or style=='jack' then
  set(j1,1,fwd,r<2 or (r>=4 and r<12));set(j1,1,'Down',style=='ryoko' and r>=8 and r<12);set(j1,1,style=='ryoko' and 'B' or 'C',r>=8 and r<10)
 elseif style=='hanzou' then
  local hitoffset=tonumber(os.getenv('ABC_DELAY') or '2');local cancel=t-afterhit>=hitoffset and t-afterhit<hitoffset+16; if cancel then set(j1,1,fwd,true);for _,k in ipairs({'A','B','C'})do set(j1,1,k,true)end else set(j1,1,fwd,r<2 or (r>=4 and r<8));set(j1,1,'C',r>=8 and r<10);set(j1,1,'D',r>=8 and r<10)end
 elseif style=='abc' then
  set(j1,1,fwd,r<10);set(j1,1,'A',r<10);set(j1,1,'B',r<10);set(j1,1,'C',r<10)
 elseif style=='kidd' then
  set(j1,1,'Down',r<3 or (r>=10 and r<12));set(j1,1,back,r>=10 and r<12);set(j1,1,'A',r<3 or (r>=10 and r<12));set(j1,1,'B',r<3 or(r>=10 and r<12));set(j1,1,'C',r>=10 and r<12)
 end
 end)
end

-- Random DM arena: native cursor, real inputs only; no stage override or RAM injection.
return function(h)
 local m=h.mem;local target=assert(tonumber(os.getenv('TARGET') or '19'));local mode=os.getenv('MODE')=='dm';local out=assert(os.getenv('OUT'));local taps={};_G.selectreal=taps;local sel,confirm,modef,start,frames=0,0,0,0,0;local last=-1;local want=mode and 1 or 0
 local rows={0x1e462,0x1e476,0x1e48a,0x1e49e};local keys={'Up','Down','Left','Right'}
 local function path(id)
  local q={{id,{}}};local seen={[id]=true};local k=1
  while k<=#q do local a=q[k];k=k+1;if a[1]==target then return a[2] end
   for i,row in ipairs(rows) do local n=m:read_u8(row+a[1]);if n~=0 and not seen[n] then local p={table.unpack(a[2])};p[#p+1]=keys[i];q[#q+1]={n,p};seen[n]=true end end
  end
 end
 local function snap(tag)h.m.screens[':screen']:snapshot(out..'/'..tag..'.png')end
 for k=0,8 do h.start1(500+k*60,8)end
 if not h.aes then h.coin(480);h.coin(580)end
 h.at(1100,function()h.p1(1101,'A',8)end)
 taps[#taps+1]=m:install_write_tap(0x10b070,0x10b071,'cursor',function(_,d,mask)if h.cpu.state.CURPC.value==0x1e1a6 and sel==0 then sel=h.frame();print('CURSOR_READY',sel,d>>8)end end)
 taps[#taps+1]=m:install_write_tap(0x10e204,0x10e205,'mode',function()if modef==0 and h.cpu.state.CURPC.value==0x24220a then modef=h.frame();if mode then h.p1(modef+90,'Right',8)end;h.p1(modef+125+tonumber(os.getenv('DELAY') or '0'),'A',8)end end)
 local nextmove=0
 local delay=tonumber(os.getenv('DELAY') or '0');local stage,opponent=0,0;local hits=0;local previous=nil;local expected={ [0x15]=2,[0x16]=3,[0x17]=4,[0x18]=5,[0x19]=6,[0x1a]=7,[0x1b]=6,[0x1c]=2 }; local joy=h.J1(); local function key(k,b) joy['P1 '..k]:set_value(b and 1 or 0) end
 emu.register_frame_done(function()
  local f=h.frame();local id=m:read_u8(0x10b070);local selected=m:read_u8(0x106004);local p=m:read_u8(0x10b408);local gs=m:read_u8(0x10b004);local dm=m:read_u8(0x105f02)
  if sel>0 and confirm==0 and f>=sel+40 and f>=nextmove then
    if last~=id then print('CURSOR',f,id);last=id end
    if id==target then snap('portrait');confirm=f;h.p1(f+10,'A',8);print('CONFIRM',f,id)
    else local pth=path(id);if not pth or #pth==0 then print('RESULT FAIL unreachable',id,target);h.m:exit();return end;h.p1(f+1,pth[1],3);nextmove=f+14 end
  end
  if confirm>0 and f==confirm+110 then snap('selected')end
  if modef>0 and gs==2 and selected==target and p==1 and m:read_u8(0x10c120)==0 and ((mode and dm>=2 and dm<=7) or (not mode and dm==0)) and m:read_u8(0x10600c)>0 and m:read_u8(0x10600c)<255 then
   frames=frames+1
   local st=m:read_u8(0x10b005);local op=m:read_u8(0x106104)
   if frames==1 then stage=st;opponent=op;start=f;print('FIGHT',f,selected,op,st,dm,'delay',delay);snap('fight') end
   if st~=stage or expected[st]~=dm or m:read_u8(0x105f7e)==0xa5 then print('RANDOM_RESULT FAIL bank/stage/override',target,st,dm);h.m:exit();return end
   local life=m:read_u8(0x10600c)*256+m:read_u8(0x10610c);if previous and life~=previous then hits=hits+1 end;previous=life
   local dx=(m:read_u16(0x100102)-m:read_u16(0x100002))&65535;if dx>=32768 then dx=dx-65536 end
   key('Right',dx>0x1000);key('Left',dx< -0x1000);key('Up',frames%71<8);key('A',frames%11<4);key('B',frames%17<4);key('C',frames%19<5);key('D',frames%37<4)
   if frames==480 then snap('fight480');print(string.format('RANDOM_RESULT PASS char=%d opponent=%d stage=%02x bank=%d frames=%d life_changes=%d delay=%d',target,opponent,stage,dm,frames,hits,delay));h.m:exit();return end
  end
  if f>=7500 then print('RANDOM_RESULT FAIL timeout',target,id,selected,p,gs,dm,sel,confirm,modef,frames);h.m:exit()end
 end)
end

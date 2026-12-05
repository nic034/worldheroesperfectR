-- Reset at title or during a real Deathmatch, then start NORMAL using real inputs.
return function(h)
 local m=h.mem; local v=emu.item(h.m.devices[':spritegen'].items['0/m_videoram'])
 local target=os.getenv('RESET_AT') or 'fight';local out=assert(os.getenv('OUT'))
 local forced_stage=tonumber(os.getenv('WHPR_REBOOT_STAGE') or '',16)
 assert(not forced_stage or (target=='fight' and forced_stage>=0x15 and forced_stage<=0x1c))
 local resets,resetf,boot,start,sel,fight,leak,errors,posttitle=0,0,0,0,0,0,0,0,0
 local bank0=nil; local want=1; local tap; local state='boot';local lastn=0; local cleared=false
 local function bank() return string.format('%08x:%08x',m:read_u32(0x2f8800),m:read_u32(0x2f8804)) end
 local function overlay()
  local n=0
  for s=355,374 do local t=v:read(s*64);local a=v:read(s*64+1);if (v:read(0x8200+s)&63)>0 and a==0xfa10 and t>=0x8000 and t<0x8230 then n=n+1 end end
  return n
 end
 local function reset(f)
  resetf=f;resets=resets+1
  print('RESET',f,target,'bank='..bank(),'dm='..m:read_u8(0x105f02),'overlay='..overlay(),
   string.format('stage=%02x',m:read_u8(0x10b005)))
  h.m.screens[':screen']:snapshot(out..'/before_reset.png')
  state='reboot';cleared=false;boot=0;start=0;sel=0;fight=0;want=0
  h.m:soft_reset()
 end
 local function play(f)
  state='playing';if not h.aes then h.coin(f+8);h.coin(f+32) end
  for k=0,8 do h.start1(f+45+k*40,8) end
 end
 h.at(5,function()
  tap=m:install_write_tap(0x10e204,0x10e205,'selector',function()
   if state=='playing' and sel==0 and h.cpu.state['CURPC'].value==0x24220a then
    sel=h.frame();print('SELECTOR',sel,'want='..want)
    if want==1 then
     h.p1(sel+90,'Right',8)
     if forced_stage then
      h.at(sel+120,function() m:write_u8(0x105f7e,0xa5);m:write_u8(0x105f7f,forced_stage) end)
     end
    end
    h.p1(sel+125,'A',8)
   end
  end)
 end)
 emu.register_frame_done(function()
  local f=h.frame();local n=overlay();local p=m:read_u8(0x10b408);local gs=m:read_u8(0x10b004);local dm=m:read_u8(0x105f02);local flag=m:read_u8(0x105f00)
  if n~=lastn and resets>0 then print('OVERLAY',f,n,bank(),dm) end;lastn=n
  if state=='reboot' and n==0 then cleared=true end
  if state=='boot' and n==20 then
   bank0=bank();boot=f;print('COLD_TITLE',f,bank0,dm)
   if target=='title' then state='waitreset';h.at(f+110,function() reset(h.frame()) end) else play(f) end
  elseif state=='reboot' and cleared and f>resetf+20 and n==20 then
   boot=f;posttitle=f;print('WARM_TITLE',f,bank(),dm,flag)
   if bank()~=bank0 or dm~=0 or flag~=0 then errors=errors+1 end
   h.m.screens[':screen']:snapshot(out..'/after_reset_title.png');play(f)
  end
  if state=='playing' then
   if p>0 and start==0 then start=f;print('START',f,p);h.at(f+60,function() h.m.screens[':screen']:snapshot(out..'/difficulty.png') end) end
   if start>0 and f>start+15 and n~=0 then leak=leak+1 end
   if start>0 and sel==0 and f>start+100 and f%40==0 then h.p1(f+1,'A',8) end
   if sel>0 and gs==2 and ((want==1 and flag==1 and dm>=2 and dm<=7) or (want==0 and flag==0 and dm==0)) and m:read_u8(0x10c120)==0 and m:read_u8(0x10600c)>0 and m:read_u8(0x10600c)<0xff then
    fight=fight+1
    if fight==1 then print('FIGHT',f,want,dm,bank());h.m.screens[':screen']:snapshot(out..'/fight.png') end
    if fight>=120 and resets==0 and target=='fight' then
     if forced_stage and m:read_u8(0x10b005)~=forced_stage then errors=errors+1 end
     reset(f)
    end
    if fight>=240 and resets==1 then
     if bank()~=bank0 then errors=errors+1 end
     print(string.format('REBOOT_RESULT target=%s resets=%d posttitle=%d fightframes=%d leakage=%d errors=%d %s',target,resets,posttitle,fight,leak,errors,leak==0 and errors==0 and 'PASS' or 'FAIL'));h.m:exit();return
    end
   end
  end
  if f>=15000 then print('REBOOT_RESULT FAIL timeout',state,resets,posttitle,fight,leak,errors);h.m:exit() end
 end)
end

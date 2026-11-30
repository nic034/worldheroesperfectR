-- Enter a real match from the new logo; use only real inputs (no RAM writes).
return function(h)
 local m=h.mem;local v=emu.item(h.m.devices[':spritegen'].items['0/m_videoram']);local want=tonumber(os.getenv('MODE') or '0'); local out=assert(os.getenv('OUT'));local boot,started,sel,done,leak,good,stable=0,0,0,0,0,0,0;local tap
 h.at(5,function()
  print('PLATFORM',h.aes)
  tap=m:install_write_tap(0x10e204,0x10e205,'selector',function()
   if sel==0 and h.cpu.state['CURPC'].value==0x24220a then
    sel=h.frame();print('SELECTOR',sel)
    if want==1 then h.p1(sel+90,'Right',8) end
    h.p1(sel+125,'A',8)
   end
  end)
 end)
 local function overlay()
  local n=0
  for s=355,374 do
   local t=v:read(s*64)
   local attr=v:read(s*64+1)
   if (v:read(0x8200+s)&63)>0 and (attr==0xf810 or attr==0xf910 or attr==0xfa10) and t>=0x8000 and t<0x8230 then
    n=n+1
   end
  end
  return n
 end
 emu.register_frame_done(function()
  local f=h.frame(); local n=overlay();local p=m:read_u8(0x10b408);local state=m:read_u8(0x10b004);local dm=m:read_u8(0x105f02);local flag=m:read_u8(0x105f00)
  if boot==0 and n==20 then
    boot=f;print('TITLE',f)
    if not h.aes then h.coin(f+8);h.coin(f+32) end
    for k=0,8 do h.start1(f+45+k*40,8) end
  end
  if boot>0 and p>0 and started==0 then started=f;print('START',f,p);h.at(f+60,function() h.m.screens[':screen']:snapshot(out..'/post_start.png') end) end
  if started>0 and f>started+15 and n~=0 then leak=leak+1 end
  if started>0 and sel==0 and f>started+100 and f%40==0 then h.p1(f+1,'A',8) end
  if sel>0 and state==2 and ((want==1 and flag==1 and dm>=2 and dm<=7) or (want==0 and flag==0 and dm==0)) and m:read_u8(0x10c120)==0 and m:read_u8(0x10600c)>0 and m:read_u8(0x10600c)<0xff then
    stable=stable+1
    if stable==1 then print('FIGHT',f,flag,dm,m:read_u8(0x10b005));h.m.screens[':screen']:snapshot(out..'/fight.png') end
    if stable>240 then done=1 end
  end
  if done==1 or f>=8000 then print(string.format('START_RESULT mode=%d boot=%d start=%d selector=%d fightframes=%d leakage=%d %s',want,boot,started,sel,stable,leak,done==1 and leak==0 and 'PASS' or 'FAIL'));h.m:exit() end
 end)
end

-- Title R: verify real tile transitions and geometry; no writes to game RAM.
return function(h)
 local m=h.mem;local v=emu.item(h.m.devices[':spritegen'].items['0/m_videoram']);local out=assert(os.getenv('OUT'));local last=nil;local n0,n1,bad=0,0,0;local on={};local captured={};local prevf=nil;local first,lastf=nil,nil
 emu.register_frame_done(function()
  local f=h.frame();local tile=v:read(378*64);local geom=v:read(0x8200+378);local active=geom==0xb603 and (tile==0x8000 or tile==0x8003)
  if active then
   local phase=tile==0x8003 and 1 or 0
   local cnt=m:read_u16(0x108206);if phase==1 then n1=n1+1 else n0=n0+1 end
   -- At frame_done the counter may have advanced by one VBL after the title hook.
   local function expected(c) return ((c-104)&65535)%296<12 and 1 or 0 end
   if phase~=expected(cnt) and phase~=expected((cnt-1)&65535) and phase~=expected((cnt+1)&65535) then bad=bad+1;print('BAD_PHASE',f,cnt,phase) end
   for i=0,2 do if v:read(378*64+2*i)~=tile+i or v:read(378*64+2*i+1)~=0x4f10 then bad=bad+1 end end
   if v:read(0x8000+378)~=0x0fff or v:read(0x8400+378)~=0x7500 or (v:read(0x8200+379)&63)~=0 then bad=bad+1 end
   if last~=phase then print(string.format('TITLE f=%d counter=%d phase=%d',f,cnt,phase));if phase==1 and last==0 then on[#on+1]=f end end
   if not captured[phase] and f>2630 then h.m.screens[':screen']:snapshot(out..'/title_'..phase..'.png');captured[phase]=true end
   last=phase;first=first or f;lastf=f
  else last=nil end
  if f>=8000 then print(string.format('TITLE_RESULT normal=%d shine=%d bad=%d active_first=%s active_last=%s onsets=%s',n0,n1,bad,tostring(first),tostring(lastf),table.concat(on,',')));h.m:exit() end
 end)
end

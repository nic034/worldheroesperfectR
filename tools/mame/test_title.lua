return function(h)
 local v=emu.item(h.m.devices[':spritegen'].items['0/m_videoram']); local out=assert(os.getenv('OUT')); local n0,n1,bad=0,0,0;local captured={};local last=false;local transitions=0;local leakage=0;local maxsprites=0;local oldleak=0;local firstleak=0
 emu.register_frame_done(function()
 local f=h.frame();local t=v:read(355*64);local active=(t==0x8000 or t==0x8118) and v:read(0x8200+355)==0xf80e
 if active then
 if v:read(0x73b0)~=0x0520 or v:read(0x73d0)~=0x0520 then bad=bad+1 end
 local phase=t==0x8118 and 1 or 0;if phase==0 then n0=n0+1 else n1=n1+1 end
 for col=0,19 do local s=355+col
 if v:read(0x8200+s)~=0xf80e or v:read(0x8000+s)~=0x0fff or v:read(0x8400+s)~=((col*16)<<7) then bad=bad+1 end
 for row=0,13 do if v:read(s*64+row*2)~=t+col*14+row or v:read(s*64+row*2+1)~=0xfa10 then bad=bad+1 end end end
 if not captured[phase] then h.m.screens[':screen']:snapshot(out..'/title_'..phase..'.png');captured[phase]=true;print('CAPTURE',f,phase) end
 if not last then transitions=transitions+1;print('TITLE_ENTER',f) end
 elseif last then print('TITLE_EXIT',f) end
 if not active then for s=355,374 do
 local tile=v:read(s*64); local attr=v:read(s*64+1); local geom=v:read(0x8200+s)
 if (geom&63)>0 and attr==0xfa10 then
 oldleak=oldleak+1
 if tile>=0x8000 and tile<0x8230 then
 leakage=leakage+1
 if firstleak<10 then print('LEAK',f,s,string.format('%04x %04x %04x',tile,attr,geom));firstleak=firstleak+1;h.m.screens[':screen']:snapshot(out..'/leak_'..f..'.png') end
 end end end end
 last=active
 if f>=8000 then print(string.format('TITLE_RESULT normal=%d shine=%d errors=%d appearances=%d leakage=%d palette_only=%d',n0,n1,bad,transitions,leakage,oldleak)); h.m:exit() end
 end)
end

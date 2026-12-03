-- WHP R: solo instrumented, no life/position injection. Only initial stage forced.
-- SCB3 occupancy follows MAME parse_sprites: 384 slots, 96 sprites per scanline,
-- chained columns inherit Y/rows. Snapshot-based estimate, NOT actual beam list.
return function(h)
 local m=h.mem; local sg=h.m.devices[':spritegen']; local v=emu.item(sg.items['0/m_videoram']); local off=emu.item(sg.items['0/m_vram_offset']); local mod=emu.item(sg.items['0/m_vram_modulo']); local cpu=h.cpu
 local stage=tonumber(assert(os.getenv('S')),16); local style=tonumber(os.getenv('STYLE') or '0'); local target=tonumber(os.getenv('N') or '1800'); local out=assert(os.getenv('OUT')); local deep=os.getenv('DEEP')=='1'
 if _G.whpr_fine_reset then
  print(string.format('FINE_RESULT FAIL stage=%02x reason=autoboot_restarted', stage))
  h.m:exit()
  return
 end
 local csv=assert(io.open(out..'/frames.csv','w'));local events=assert(io.open(out..'/events.tsv','w'))
 csv:write('frame,stage,x1,x2,y1,y2,life1,life2,sep,active_bg,peak,over96,player_drop_lines,bg_drop_lines,pool,lock\n')
 events:write('frame\tkind\tdetail\n')
 local active=false;local n=0;local finish=false;local maxpeak=0;local overlines=0;local playerdrop=0;local bgdrop=0;local poolmax=0;local blank=0;local damage=0;local far=0;local close=0;local contact=0;local hits={0,0};local trap=0;local changes=0;local ycross=0;local datawrites=0;local mid=0;local a6bad=0;local prev=nil;local nearprev=false;local shots=0;local lastshot=-100;local dmgpc={};local details={};local lastfight=false;local fights=0
 local function event(kind,detail) events:write(string.format('%d\t%s\t%s\n',h.frame(),kind,detail)) end
 local function snap(kind) if shots<18 and h.frame()-lastshot>=30 then shots=shots+1;lastshot=h.frame();h.m.screens[':screen']:snapshot(string.format('%s/%s_%06d.png',out,kind,h.frame())) end end
 local function xdist(a,b) local d=math.abs(a-b);return math.min(d,65536-d)/256 end
 if not h.aes then h.coin(480); h.coin(580) end
 for k=0,8 do h.start1(500+k*60,8) end
 for k=0,6 do h.p1(1100+k*40,'A',8) end
 for f=400,2400,50 do h.at(f,function() m:write_u8(0x105f7e,0xa5);m:write_u8(0x105f7f,stage) end) end
 h.p1(1520,'Right',8);h.p1(1570,'A',8)
 local joy=h.J1(); local function set(k,b) joy['P1 '..k]:set_value(b and 1 or 0) end
 local function release() for _,k in ipairs({'Left','Right','Up','A','B','C','D'}) do set(k,false) end end
 local function isfight() return m:read_u8(0x10b005)==stage and m:read_u8(0x105f02)>=2 and m:read_u8(0x105f02)<=7 and m:read_u8(0x10b004)==2 and m:read_u8(0x10c120)==0 end
 -- Damage writes captured at their actual PC; proximity only a triage heuristic, not hitbox proof.
 local taps={};_G.whpr_fine_taps=taps;for p=0,1 do local a=0x10600c+p*256;taps[#taps+1]=m:install_write_tap(a,a+1,'life'..p,function(addr,data,mask)
   if not active or (mask&0xff00)==0 then return end
   local old=m:read_u8(a);local new=(data>>8)&255;if old==new or old==255 then return end
   local pc=cpu.state['CURPC'].value;local attack=m:read_u16(a+0x44);local sep=xdist(m:read_u16(0x100002),m:read_u16(0x100102));local flag=m:read_u8(a+0xca);local istrap=attack>=0x990 and attack<=0x993
   if new<old or new==255 then damage=damage+1;hits[p+1]=hits[p+1]+1;dmgpc[pc]=(dmgpc[pc] or 0)+1;if istrap then trap=trap+1 elseif sep>100 then far=far+1 end
   event('DAMAGE',string.format('p=%d old=%02x new=%02x attack=%04x flag=%02x sep=%.2f pc=%06x',p+1,old,new,attack,flag,sep,pc)) end
 end) end
 -- Use the LSPC's saved internal offset, not a guessed address shadow. Distinguish
 -- position changes and tile changes inside the visible raster; SCB4 slot 50 is intentional.
 if deep then taps[#taps+1]=m:install_write_tap(0x3c0002,0x3c0003,'fine_vram',function(_,data,mask)
  if not active then return end
  datawrites=datawrites+1;local a=off:read(0);local sl=nil;local kind=nil
  if a>=0x8000 and a<0x8600 then sl=a&511;kind=(a>>9)&3 elseif a<0x1440 then sl=a>>6;kind=3 end
  if not sl or sl<1 or sl>81 or (kind==2 and sl==50) then return end
  local old=v:read(a);local new=(old&(~mask&65535))|(data&mask);if old==new then return end
  changes=changes+1;local line=(m:read_u16(0x3c0006)>>7)-0xf8
  if line<16 or line>=240 then return end
  -- resolve chained Y; actual zoom/visible pixels may differ, classify candidates only
  local head=sl;local sy=v:read(0x8200+head);while head>0 and (sy&64)~=0 do head=head-1;sy=v:read(0x8200+head) end
  local rows=sy&63;local y=(512-(sy>>7))&511
  if rows>0 and (rows>=32 or ((line-y)&511)<rows*16) then mid=mid+1;local pc=cpu.state['CURPC'].value;local key=string.format('%06x/%d/%d',pc,kind,sl);details[key]=(details[key] or 0)+1;if mid<=100 then event('MID_VISIBLE',string.format('line=%d slot=%d addr=%04x old=%04x new=%04x pc=%06x',line,sl,a,old,new,pc)) end end
 end) end
 local function summary(reason)
  if finish then return end;finish=true;release();csv:close();events:close();local f=assert(io.open(out..'/summary.txt','w'))
  local s=string.format('FINE stage=%02x style=%d frames=%d fights=%d damage=%d p1=%d p2=%d traps=%d far=%d near_frames=%d contact_entries=%d peak=%d over_lines=%d player_drop=%d bg_drop=%d blank=%d pool=%d writes=%d bg_changes=%d mid_visible=%d',stage,style,n,fights,damage,hits[1],hits[2],trap,far,close,contact,maxpeak,overlines,playerdrop,bgdrop,blank,poolmax,datawrites,changes,mid);print(s);f:write(s..'\n');for pc,c in pairs(dmgpc) do f:write(string.format('DAMAGE_PC %06x %d\n',pc,c)) end;for k,c in pairs(details) do f:write('MID_PC '..k..' '..c..'\n') end;f:close()
  local pass = not reason and n == target
  print(string.format('FINE_RESULT %s stage=%02x frames=%d/%d reason=%s',
    pass and 'PASS' or 'FAIL', stage, n, target, reason or 'complete'))
  h.m:exit()
 end
 _G.whpr_fine_reset = emu.add_machine_reset_notifier(function()
  summary('unexpected_reset')
 end)
 _G.whpr_fine_stop = emu.add_machine_stop_notifier(function()
  if not finish then
   print(string.format('FINE_RESULT FAIL stage=%02x frames=%d/%d reason=early_stop', stage, n, target))
  end
 end)
 emu.register_frame_done(function()
  local f=h.frame();if f>target+11500 then summary('insufficient_combat_frames');return end
  active=isfight() and f>2000
  if not active then prev=nil;nearprev=false;lastfight=false;release();if f>3200 and f%90<5 then set('A',true) end;return end
  if not lastfight then fights=fights+1;lastfight=true end
  n=n+1;local x1,x2=m:read_u16(0x100002),m:read_u16(0x100102);local y1,y2=m:read_u16(0x100000),m:read_u16(0x100100);local sep=xdist(x1,x2);local near=sep<24 and xdist(y1,y2)<24;if near then close=close+1;if not nearprev then contact=contact+1 end end;nearprev=near
  local pool=m:read_u16(0x107204)+m:read_u16(0x107200);poolmax=math.max(poolmax,pool)
  -- exact static SCB3 demand per line (visible scanlines 16..239). Offscreen X still consumes slots.
  local cnt,pd,bd={}, {}, {};for l=16,239 do cnt[l]=0 end;local rows,y=0,0;local bg=0
  for sl=0,383 do local sy=v:read(0x8200+sl);if (sy&64)==0 then rows=sy&63;y=(512-(sy>>7))&511 end
   if rows>0 then if sl>=1 and sl<=81 then bg=bg+1 end
    for l=16,239 do if rows>=32 or ((l-y)&511)<rows*16 then cnt[l]=cnt[l]+1;if cnt[l]>96 then if sl>=100 and sl<=244 then pd[l]=true elseif sl>=1 and sl<=81 then bd[l]=true end end end end
   end
  end
  local peak,ol,pl,bl=0,0,0,0;for l=16,239 do peak=math.max(peak,cnt[l]);if cnt[l]>96 then ol=ol+1 end;if pd[l] then pl=pl+1 end;if bd[l] then bl=bl+1 end end
  maxpeak=math.max(maxpeak,peak);overlines=overlines+ol;playerdrop=playerdrop+pl;bgdrop=bgdrop+bl
  if ol>0 then event('SCANLINE_BUDGET',string.format('peak=%d lines=%d player_band=%d bg=%d',peak,ol,pl,bl));snap('budget') end
  if prev and prev-bg>=4 then blank=blank+1;event('BG_DROP',string.format('%d -> %d',prev,bg));snap('bgdrop') end;prev=bg
  csv:write(string.format('%d,%02x,%d,%d,%d,%d,%d,%d,%.3f,%d,%d,%d,%d,%d,%d,%d\n',f,m:read_u8(0x10b005),x1,x2,y1,y2,m:read_u8(0x10600c),m:read_u8(0x10610c),sep,bg,peak,ol,pl,bl,pool,m:read_u8(0x10c120)))
  if style~=2 then
   if style==0 then set('Left',x1>x2+0x1000);set('Right',x1+0x1000<x2);set('Up',n%113<7) else local retreat=(n//180)%4==0;set('Left',(x1>x2)~=retreat);set('Right',(x1<x2)~=retreat);set('Up',n%71<8) end
   set('A',n%11<4);set('B',n%17<4);set('C',n%19<5);set('D',n%37<4)
  end
  if n>=target then summary() end
 end)
end

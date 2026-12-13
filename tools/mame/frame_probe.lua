-- Two-player frame-data diagnostic. The fixture changes selection only, not physics/life/stun.
return function(h, controller)
 local m=h.mem;local cpu=h.cpu;local taps={};_G.looptaps=taps
 local attacker = tonumber(os.getenv('WHPR_SIDE') or '1')
 assert(attacker == 1 or attacker == 2, 'WHPR_SIDE must be 1 or 2')
 local defender = 3 - attacker
 local attack_ram = 0x100000 + (attacker - 1) * 0x100
 local defend_ram = 0x100000 + (defender - 1) * 0x100
 local corner = os.getenv('WHPR_CORNER') or (attacker == 1 and 'Right' or 'Left')
 assert(corner == 'Right' or corner == 'Left', 'WHPR_CORNER must be Right or Left')
 local crouch = os.getenv('WHPR_DUCK') == '1'
 local escape_duck = os.getenv('ESCAPE_DUCK')
 local crouch_guard = escape_duck == '1' or (escape_duck == nil and crouch)
 local char = assert(tonumber(os.getenv('WHPR_CHAR') or '9'))
 local target = assert(tonumber(os.getenv('WHPR_TARGET') or '2'))
 local ref = os.getenv('REF') == '1'
 local dm = os.getenv('WHPR_MODE') == 'dm'
 local style = os.getenv('WHPR_STYLE') or 'ryoko'
 local defense = os.getenv('WHPR_DEFENSE') or 'neutral'
 local special = style == 'normal_throw' or style == 'projectile'
 if special then
  assert(defense == 'neutral' or defense == 'guard' or defense == 'retreat',
      'WHPR_DEFENSE must be neutral, guard or retreat')
 end
 local contact_buttons = {'A', 'B', 'C', 'D'}
 local period = tonumber(os.getenv('WHPR_PERIOD') or '28')
 local frames = tonumber(os.getenv('WHPR_FRAMES') or '900')
 local selector, start
 local j1, j2 = h.J1(), h.J2()
 if attacker == 2 then j1, j2 = j2, j1 end
 local output = assert(os.getenv('OUT'))
 local out = assert(io.open(output .. '/frames.csv', 'w'))
 local hits, guards, lastdmg, afterhit, hitcode = 0, 0, -1, -100, 0
 local phase, phasef, prevstate, posef = 0, 0, -1, -100

 local function pc() return cpu.state.CURPC.value end
 for slot = 0, 1 do
  local addr = 0x106004 + 0x100 * slot
  taps[#taps + 1] = m:install_write_tap(addr, addr + 1, 'char' .. slot, function(_, data, mask)
   if mask & 0xff00 == 0 or pc() ~= 0x1d7b4 + 6 * slot then return end
   local id = slot == attacker - 1 and char or target
   print('FIXTURE_CHAR', h.frame(), slot + 1, id)
   return (data & 0xff) | (id << 8)
  end)
 end
 if not ref then
  taps[#taps+1] = m:install_write_tap(0x10e204, 0x10e205, 'select', function()
   if selector or pc() ~= 0x24220a then return end
   selector = h.frame()
   if dm and os.getenv('STAGE') then
    m:write_u8(0x105f7e, 0xa5)
    m:write_u8(0x105f7f, tonumber(os.getenv('STAGE'), 16))
    print('FIXTURE_STAGE', os.getenv('STAGE'))
   end
   if dm then
    h.p1(selector+60, 'Right', 8)
    h.p2(selector+70, 'Right', 8)
   end
   h.p1(selector+100, 'A', 8)
   h.p2(selector+120, 'A', 8)
  end)
 end
 local boot_offset = tonumber(os.getenv('WHPR_BOOT_OFFSET') or '0')
 if not h.aes then
  for _, f in ipairs({480, 520, 560, 600}) do h.coin(f + boot_offset) end
 end
 for k = 0, 8 do h.start1(500 + k * 60 + boot_offset, 8) end
 h.start2(1000 + boot_offset, 8)
 h.start2(1060 + boot_offset, 8)
 local speed_preview = (os.getenv('WHPR_NATIVE_TURBO') or '') ~= ''
 local speed_menu_seen = false
 local function accepting_character_inputs()
  return not selector and not start and not speed_menu_seen
 end
 for k = 0, 30 do
  local f = 1100 + k * 40 + boot_offset
  h.at(f, function() if accepting_character_inputs() then h.p1(f + 1, 'A', 8) end end)
  h.at(f + 20, function() if accepting_character_inputs() then h.p2(f + 21, 'A', 8) end end)
 end
 local function set(fields, role, control, down)
  local side = role == 1 and attacker or defender
  fields['P' .. side .. ' ' .. control]:set_value(down and 1 or 0)
 end
 local function signed(word) return word >= 0x8000 and word - 65536 or word end
 local function st(base) return (m:read_u16(base + 0x60da) - m:read_u16(base + 0x64)) & 0xffff end

 local life_addr = defend_ram + 0x600c
 taps[#taps + 1] = m:install_write_tap(life_addr, life_addr + 1, 'damage', function(_, data, mask)
  if not start or mask & 0xff00 == 0 then return end
  local old, new = m:read_u8(life_addr), data >> 8
  if new >= old and new ~= 255 then return end
  hits = hits + 1
  local flags = m:read_u8(defend_ram + 0x60d6)
  if flags & 0x80 ~= 0 then guards = guards + 1 end
  local t = h.frame() - start
  hitcode = m:read_u16(defend_ram + 0x6050)
  print(string.format('HIT t=%d code=%04x life=%d->%d state=%x flags=%x gap=%d pc=%x',
      t, hitcode, old, new, st(defend_ram), flags, lastdmg >= 0 and t - lastdmg or 0, pc()))
  lastdmg, afterhit = t, t
 end)

 -- CSV fields ending in 1 describe the attacker. Fields ending in 2 describe the defender.
 out:write('t,st1,st2,atk1,atk2,life1,life2,stun1,stun2,hitstop1,hitstop2,flags1,flags2,x1,x2,y1,y2,input1,input2,hero1,dizzy2\n')
 emu.register_frame_done(function()
 local f = h.frame()
 if speed_preview and m:read_u8(0x105f81) == 1 then speed_menu_seen = true end
 if f >= 6500 or (start and f - start >= frames) then
  out:close()
  print('LOOP_RESULT', start or 0, char, style, period, hits, guards)
  h.m:exit()
  return
 end
 local life1 = m:read_u8(attack_ram + 0x600c)
 if not start then
  local fight = (ref or selector) and m:read_u8(0x10b408) == 3
      and m:read_u8(0x10b004) == 2 and m:read_u8(0x10c120) == 0
      and m:read_u8(attack_ram + 0x6004) == char and m:read_u8(defend_ram + 0x6004) == target
  local ready = (not dm and m:read_u8(0x10c109) == 0x99)
      or (dm and m:read_u8(0x105f02) >= 2 and life1 > 0 and life1 < 255)
  if fight and ready then
   start = f
   h.m.screens[':screen']:snapshot(output .. '/fight.png')
   print('FIGHT', f, char, target, style, period, attacker, corner)
   print(string.format('FIGHT_WINDOW mode=%d stage=%02x bank=%d', m:read_u8(0x105f00),
    m:read_u8(0x10b005), m:read_u8(0x105f02)))
  end
  return
 end
 local t = f - start
 local s1, s2 = st(attack_ram), st(defend_ram)
 if t >= 185 and t <= 240 then
  print(string.format('ANIM %d %04x %08x %04x %04x %08x', t, s1, m:read_u32(attack_ram + 0x60d0),
      m:read_u16(attack_ram + 0x60e0), m:read_u16(attack_ram + 0x60d8), m:read_u32(attack_ram + 4)))
 end
 if t == 200 then h.m.screens[':screen']:snapshot(output .. '/move.png') end
 local x1, x2 = m:read_u16(attack_ram + 2), m:read_u16(defend_ram + 2)
 local dx = signed((x2 - x1) & 0xffff)
 local right = dx > 0
 out:write(table.concat({
     t, s1, s2, m:read_u16(attack_ram + 0x60f8), m:read_u16(defend_ram + 0x60f8),
     life1, m:read_u8(life_addr), m:read_u16(attack_ram + 0x6068), m:read_u16(defend_ram + 0x6068),
     m:read_u8(attack_ram + 0x6045) & 127, m:read_u8(defend_ram + 0x6045) & 127,
     m:read_u8(attack_ram + 0x60d6), m:read_u8(defend_ram + 0x60d6),
     x1, x2, m:read_u16(attack_ram), m:read_u16(defend_ram),
     m:read_u8(attack_ram + 0x6000), m:read_u8(defend_ram + 0x6000),
     m:read_u8(attack_ram + 0x6a18), m:read_u8(defend_ram + 0x6035),
 }, ',') .. '\n')

 -- Move both towards the chosen corner before executing a scripted loop.
 for _, key in ipairs({'Left','Right','Up','Down','A','B','C','D'}) do
  set(j1, 1, key, false)
  set(j2, 2, key, false)
 end
 if controller then
  controller(t, set, j1, j2, right)
  return
 end
 if special then
  local direction = right and 'Right' or 'Left'
  local pulse = t % 80
  if defense ~= 'neutral' and (style == 'projectile' or t >= 50) then
   set(j2, 2, direction, true)
   set(j2, 2, 'Down', defense == 'guard')
  end
  if style == 'normal_throw' then
   local press = pulse >= 52 and pulse < 54
   local back = right and 'Left' or 'Right'
   local reverse = press and t // 80 % 2 == 1
   set(j1, 1, reverse and back or direction, true)
   set(j1, 1, 'A', press)
   set(j1, 1, 'B', press)
  else
   set(j1, 1, 'Down', pulse < 8)
   set(j1, 1, direction, pulse >= 4 and pulse < 12)
   set(j1, 1, 'A', pulse >= 8 and pulse < 12)
  end
  return
 end
 if style == 'contact' then
  -- The attacker's forward direction is also the defender's retreat direction.
  local direction = right and 'Right' or 'Left'
  local cycle = t // 96 % 4
  local pulse = t % 18
  set(j1, 1, direction, math.abs(dx) > 0x0d00 or pulse < 4)
  if cycle == 1 then
   set(j2, 2, 'Down', true)
   set(j2, 2, direction, true)
  elseif cycle == 2 then
   set(j2, 2, 'Up', t % 50 < 5)
  elseif cycle == 3 then
   set(j1, 1, 'Up', t % 52 < 5)
  end
  if math.abs(dx) < 0x2400 and pulse >= 5 and pulse < 8 then
   set(j1, 1, contact_buttons[t // 18 % #contact_buttons + 1], true)
  end
  return
 end
 if style == 'ryoko_loop' then
  -- Give the defender a head start into the corner, then approach into MP range.
  if t < 191 then
   set(j2, 2, corner, t ~= 100)
   set(j1, 1, corner, t >= 101 and t < 187)
   return
  end
 elseif t < 160 then
  set(j1, 1, corner, t >= tonumber(os.getenv('APPROACH_DELAY') or '0'))
  set(j2, 2, corner, true)
  return
 end
 if t < 185 then return end
 set(j2, 2, 'Down', crouch)
 local r=(t-185)%period
 local fwd=right and 'Right' or 'Left';local back=right and 'Left' or 'Right'
 if os.getenv('ESCAPE') == '1' and hits > 0 then
  if os.getenv('ESCAPE_JUMP') == '1' then
   set(j2, 2, 'Up', true)
   set(j2, 2, 'Down', false)
  else
   set(j2, 2, fwd, true)
   set(j2, 2, 'Down', crouch_guard)
  end
 end
 if style=='ryoko' or style=='jack' then
  set(j1,1,fwd,r<2 or (r>=4 and r<12));set(j1,1,'Down',style=='ryoko' and r>=8 and r<12);set(j1,1,style=='ryoko' and 'B' or 'C',r>=8 and r<10)
 elseif style=='hanzou' then
  local hitoffset=tonumber(os.getenv('ABC_DELAY') or '2');local cancel=t-afterhit>=hitoffset and t-afterhit<hitoffset+16; if cancel then set(j1,1,fwd,true);for _,k in ipairs({'A','B','C'})do set(j1,1,k,true)end else set(j1,1,fwd,r<2 or (r>=4 and r<8));set(j1,1,'C',r>=8 and r<10);set(j1,1,'D',r>=8 and r<10)end
 elseif style=='abc' then
  set(j1,1,fwd,r<10);set(j1,1,'A',r<10);set(j1,1,'B',r<10);set(j1,1,'C',r<10)
 elseif style=='ryoko_hk' then
  set(j1,1,fwd,r<2 or (r>=4 and r<12));set(j1,1,'C',r>=8 and r<10);set(j1,1,'D',r>=8 and r<10)
 elseif style=='hanzou_hp' then
  if s1==12 then set(j1,1,'A',true);set(j1,1,'B',true);phase=0
  elseif s1>=0x40 and s1<=0x8f then
   phase=0
   if t-afterhit>=tonumber(os.getenv('ABC_DELAY') or '1') and t-afterhit<40 then set(j1,1,fwd,os.getenv('NEUTRAL')~='1');for _,k in ipairs({'A','B','C'})do set(j1,1,k,true)end end
  elseif s1==0x93 or s1==0x90 then
   if prevstate~=s1 then posef=t end;local dt=t-posef;local q=tonumber(os.getenv('BUFFER') or '5');set(j1,1,fwd,(dt>=q and dt<q+2) or dt>=q+4);phase=0
  elseif s1==5 or s1==9 or s1==7 or s1==4 then
   if phase==0 then phase=1;phasef=t end
   local dt=t-phasef;set(j1,1,fwd,dt<2 or dt>=4);if dt>12 then phase=0 end
  else phase=0 end
  prevstate=s1
 elseif style=='ryoko_fast' then
  if s1==12 then set(j1,1,fwd,os.getenv('NEUTRAL')~='1');set(j1,1,'Down',true);set(j1,1,'B',true);phase=0
  elseif s1==0x5f then phase=0
  elseif s1==5 or s1==9 or s1==7 or s1==4 then
   if phase==0 then phase=1;phasef=t end
   local dt=t-phasef
   set(j1,1,fwd,dt<2 or dt>=4)
   if dt>12 then phase=0 end
  else phase=0 end
 elseif style=='kidd_hk' then
  if s1>=0x40 and s1<0x90 then
   local dt=t-afterhit;if dt>=0 then set(j1,1,'Down',true);set(j1,1,back,true)end;local q=tonumber(os.getenv('ABC_DELAY') or '16')
   if dt>=q and dt<40 and (dt-q)%4<2 then set(j1,1,'Down',true);if os.getenv('HOP_BACK')=='1' then set(j1,1,back,true) end;for _,k in ipairs({'A','B','C'})do set(j1,1,k,true)end end
  elseif s1>=0x90 and s1<0xa0 then
   if prevstate~=s1 then posef=t end
   if t-posef>=4 and (t-posef)%4<2 then set(j1,1,'C',true);set(j1,1,'D',true)end
  else
   if t%6<2 then set(j1,1,'C',true);set(j1,1,'D',true)end
  end
  prevstate=s1
 elseif style=='kidd_pulse' then
  set(j1,1,'Down',true)
  if s1>=0x40 and s1<0x90 then
   local dt=t-afterhit;local q=tonumber(os.getenv('ABC_DELAY') or '16')
   if dt>=q and dt<40 and (dt-q)%4<2 then set(j1,1,back,true);for _,k in ipairs({'A','B','C'})do set(j1,1,k,true)end end
  elseif s1>=0x90 and s1<0xa0 then
   if prevstate~=s1 then posef=t end
   if t-posef>=4 and (t-posef)%4<2 then set(j1,1,'A',true);set(j1,1,'B',true)end
  else
   if t%6<2 then set(j1,1,'A',true);set(j1,1,'B',true) end
  end
  prevstate=s1
 elseif style=='kidd_hop' then
  -- HP while crouching, cancel into downward ABC after impact; repeat on recovery.
  if s1==0x60 or s1==0x48 or s1==0x62 or s1==0x66 or s1==0x72 then
   if t-afterhit>=tonumber(os.getenv('ABC_DELAY') or '1') and t-afterhit<45 then set(j1,1,'Down',true);if os.getenv('HOP_BACK')=='1' then set(j1,1,back,true) end;for _,k in ipairs({'A','B','C'})do set(j1,1,k,true)end end
  elseif s1>=0x90 and s1<=0x9f then
   if prevstate~=s1 then posef=t end
   if t-posef>=tonumber(os.getenv('HOP_DELAY') or '5') then set(j1,1,'Down',true);set(j1,1,'A',true);set(j1,1,'B',true) end
  else set(j1,1,'Down',true);set(j1,1,'A',true);set(j1,1,'B',true) end
  prevstate=s1
 elseif style=='kidd_fast' then
  if s1==0x60 or s1==0x48 then
   if afterhit>=0 and t-afterhit>=tonumber(os.getenv('ABC_DELAY') or '1') then set(j1,1,back,true);set(j1,1,'Down',true);for _,k in ipairs({'A','B','C'})do set(j1,1,k,true)end end
  elseif s1==0x90 or s1==0x93 then
   if prevstate~=s1 then posef=t end
   if t-posef>=tonumber(os.getenv('HOP_DELAY') or '5') then set(j1,1,'Down',true);set(j1,1,'A',true);set(j1,1,'B',true) end
  else set(j1,1,'Down',true);set(j1,1,'A',true);set(j1,1,'B',true) end
  prevstate=s1
 elseif style=='hanzou_buffer' then
  local hk=os.getenv('HK')=='1'; local a,b=hk and 'C' or 'A',hk and 'D' or 'B'
  if s1==12 then
   if prevstate~=12 then phasef=t end
   set(j1,1,fwd,true)
   if t-phasef>=tonumber(os.getenv('DASH_WAIT') or '0') then set(j1,1,a,true);set(j1,1,b,true)end
  elseif s1>=0x40 and s1<=0x8f then
   local dt=t-afterhit
   if dt>=tonumber(os.getenv('ABC_DELAY') or '1') and dt<32 then
    local dir=os.getenv('ABC_DIR') or (os.getenv('NEUTRAL')=='1' and 'neutral' or 'forward');set(j1,1,fwd,dir=='forward' or dir=='downforward');set(j1,1,back,dir=='back' or dir=='downback');set(j1,1,'Down',dir=='down' or dir=='downback' or dir=='downforward');for _,k in ipairs({'A','B','C'})do set(j1,1,k,true)end
   end
  else
   set(j1,1,fwd,(t%4)<2)
  end
  prevstate=s1
 elseif style=='ryoko_hk_timed' then
  local q=tonumber(os.getenv('BUFFER') or '0');local dw=tonumber(os.getenv('DASH_WAIT') or '0')
  if s1==0x57 then
   local dt=t-afterhit
   if hitcode==0x04ba or hitcode==0x04bb then if dt>=q then set(j1,1,fwd,(dt-q)%4<2)end end
  elseif s1==12 then
   if prevstate~=12 then phasef=t end
   set(j1,1,fwd,true)
   if t-phasef>=dw then set(j1,1,'C',true);set(j1,1,'D',true) end
  else set(j1,1,fwd,(t%4)<2)end
  prevstate=s1
 elseif style=='ryoko_tuned' then
  local q=tonumber(os.getenv('BUFFER') or '0');local dw=tonumber(os.getenv('DASH_WAIT') or '0');local pulse=tonumber(os.getenv('PULSE') or '4');local hold=tonumber(os.getenv('HOLD') or '2')
  if s1==95 then
   local dt=t-afterhit
   if (hitcode==0x04be or os.getenv('FIRST')=='1' and hitcode==0x04bd) and dt>=q then
    set(j1,1,fwd,(dt-q)%pulse<hold)
    if os.getenv('EARLY_ATTACK')=='1' then set(j1,1,'Down',true);set(j1,1,'B',(dt-q)%pulse<hold)end
   end
  elseif s1==12 then
   if prevstate~=12 then phasef=t end
   set(j1,1,fwd,os.getenv('RELEASE_DASH')~='1')
   if t-phasef>=dw then set(j1,1,'Down',true);set(j1,1,'B',true) end
  else set(j1,1,fwd,(t%pulse)<hold) end
  prevstate=s1
 elseif style=='dio_hop_loop' then
  if prevstate~=s1 then phasef=t;if s1==0x92 or s1==0x93 or s1==0x90 or s1==0x91 then phase=phase+1 end end
  local dt=t-phasef;local pulse=tonumber(os.getenv('PULSE') or '4');local delay=tonumber(os.getenv('HOP_DELAY') or '0')
  if phase>1 and os.getenv('NEXT_DELAY') then delay=tonumber(os.getenv('NEXT_DELAY')) end
  if phase%2==0 and os.getenv('EVEN_DELAY') then delay=tonumber(os.getenv('EVEN_DELAY')) end
  if s1==0x92 or s1==0x93 or s1==0x90 or s1==0x91 then
   if dt>=delay then set(j1,1,'C',true);set(j1,1,'D',true)end
  elseif s1==0x8e then
   set(j1,1,fwd,true)
   if os.getenv('AIR_BUFFER')=='1' then set(j1,1,'Down',true);if t%pulse<2 then for _,k in ipairs({'A','B','C'})do set(j1,1,k,true)end end end
  else
   set(j1,1,'Down',true);set(j1,1,os.getenv('HOP_BACK')=='1' and back or fwd,true)
   if dt>=tonumber(os.getenv('LAND_DELAY') or '0') and t%pulse<2 then for _,k in ipairs({'A','B','C'})do set(j1,1,k,true)end end
  end
  prevstate=s1
 elseif style=='dio_hop' then
  if prevstate~=s1 then phasef=t end
  local dt=t-phasef
  if s1>=0x90 and s1<=0x9f or s1>=0x10 and s1<=0x1f then
   if dt>=tonumber(os.getenv('HOP_DELAY') or '0') then set(j1,1,'C',true);set(j1,1,'D',true)end
  elseif s1>=0x40 and s1<=0x8f then
   if t-afterhit>=tonumber(os.getenv('ABC_DELAY') or '0') then set(j1,1,'Down',true);set(j1,1,os.getenv('HOP_BACK')=='1' and back or fwd,true);if t%4<2 then for _,k in ipairs({'A','B','C'})do set(j1,1,k,true)end end end
  else
   set(j1,1,'Down',true);set(j1,1,os.getenv('HOP_BACK')=='1' and back or fwd,true)
   if t%6>=2 and t%6<4 then for _,k in ipairs({'A','B','C'})do set(j1,1,k,true)end end
  end
  prevstate=s1
 elseif style=='dio_saver' then
  if s1>=0x100 and s1<=0x106 then
   if prevstate~=s1 then phasef=t end
   local dt=t-phasef;local q=tonumber(os.getenv('BUFFER') or '10');local r=(dt-q)%12
   if dt>=q then set(j1,1,'Down',r<5);set(j1,1,fwd,r>=3 and r<10);set(j1,1,os.getenv('BUTTON') or 'A',r>=6 and r<8) end
  else
   local r=(t-185)%12
   set(j1,1,'Down',r<5);set(j1,1,fwd,r>=3 and r<10);set(j1,1,os.getenv('BUTTON') or 'A',r>=6 and r<8)
  end
  prevstate=s1
 elseif style == 'ryoko_loop' then
  set(j1, 1, fwd, s1 == 0x0c or (t - afterhit) % 2 == 0)
  if s1 == 0x0c then
   set(j1, 1, 'Down', true)
   -- A new B edge during early dash releases the crouching attack immediately.
   set(j1, 1, 'B', (t - 101) % 2 == 0)
  end
 elseif style=='ryoko_timed' then
  local q=tonumber(os.getenv('BUFFER') or '0'); local dw=tonumber(os.getenv('DASH_WAIT') or '0')
  if s1==95 then
   local dt=t-afterhit
   if hitcode==0x04be and dt>=q then
    set(j1,1,fwd,(dt-q)%4<2)
   end
  elseif s1==12 then
   if prevstate~=12 then phasef=t end
   set(j1,1,fwd,true)
   if t-phasef>=dw then set(j1,1,'Down',true);set(j1,1,'B',true) end
  else set(j1,1,fwd,(t%4)<2) end
  prevstate=s1
 elseif style=='ryoko_buffer' then
  local q=tonumber(os.getenv('BUFFER') or '10')
  if s1==95 then
   local dt=t-afterhit
   if hitcode==0x04be and dt>=q then set(j1,1,fwd,(dt-q)%4<2) end
  elseif s1==12 then
   set(j1,1,fwd,true);set(j1,1,'Down',true);set(j1,1,'B',true)
  else
   set(j1,1,fwd,(t%4)<2)
  end
 elseif style=='dio_dash' then
  if s1==12 then
   if prevstate~=12 then phasef=t end
   set(j1,1,fwd,true)
   if t-phasef>=tonumber(os.getenv('DASH_WAIT') or '0') then
    set(j1,1,'Down',os.getenv('ATTACK_DOWN')=='1')
    for k in (os.getenv('BUTTON') or 'C'):gmatch('.') do set(j1,1,k,true) end
   end
  else set(j1,1,fwd,(t%4)<2) end
  prevstate=s1
 elseif style=='muscle_chain' then
  -- Initial short back/forward motion, then crouching kick links.
  if phase==0 then
   if t-185<tonumber(os.getenv('BACK_TIME') or '12') then set(j1,1,back,true);set(j1,1,'Down',true)
   else set(j1,1,fwd,true);set(j1,1,'C',t-185>=tonumber(os.getenv('BACK_TIME') or '12')+2 and (t-185-tonumber(os.getenv('BACK_TIME') or '12')-2)%4<2) end
   if s1==0x100 then phase=1;phasef=t end
  elseif phase==1 then
   set(j1,1,'Down',true);set(j1,1,back,os.getenv('BUFFER_CHARGE')=='1')
   if s1<0x40 or s1==0x100 and t-afterhit>=tonumber(os.getenv('LINK_DELAY') or '30') then set(j1,1,'C',(t%4)<2) end
   if s1>=0x40 and s1<0x90 then phase=2;phasef=t end
  elseif phase==2 then
   set(j1,1,'Down',true);set(j1,1,back,os.getenv('BUFFER_CHARGE')=='1');set(j1,1,'D',t-phasef>=tonumber(os.getenv('MK_DELAY') or '6') and t%4<2)
   if s1~=prevstate and s1>=0x40 and s1<0x90 then phase=3;phasef=t end
  elseif phase==3 then
   local dt=t-phasef; local rc=tonumber(os.getenv('RECHARGE') or os.getenv('BACK_TIME') or '12')
   set(j1,1,'Down',dt<rc);set(j1,1,back,dt<rc)
   if dt>=rc then set(j1,1,fwd,true);set(j1,1,'C',(dt-rc)%4<2)end
   if s1==0x100 then phase=1;phasef=t end
  end
  prevstate=s1
 elseif style=='muscle_isolate' then
  local dt=(t-185)%period
  if dt<period-8 then set(j1,1,back,true);set(j1,1,'Down',os.getenv('CHARGE_STAND')~='1')
  else set(j1,1,fwd,true);set(j1,1,os.getenv('BUTTON') or 'C',dt>=period-6) end
 elseif style=='muscle_charge' then
  local dt=(t-185)%period
  if dt<period-5 then
   set(j1,1,back,true);set(j1,1,'Down',true)
   if dt>=8 and dt<12 then set(j1,1,'C',true) end
   if dt>=24 and dt<28 then set(j1,1,'D',true) end
  else
   set(j1,1,fwd,true);set(j1,1,'C',dt>=period-3)
  end
 elseif style=='muscle' then
  -- Charge back, then forward+C. Follow with crouching weak/medium kicks.
  set(j1,1,back,r<period-4 and r>=20);set(j1,1,fwd,r>=period-4);set(j1,1,'Down',r<period-4);set(j1,1,'C',r==2 or r==period-3);set(j1,1,'D',r==10)
 elseif style=='dio' then
  -- Quarter-circle forward + weak kick, repeated.
  set(j1,1,'Down',r<5);set(j1,1,fwd,r>=3 and r<10);set(j1,1,'C',r>=6 and r<8)
 elseif style=='kidd' then
  set(j1,1,'Down',r<3 or (r>=10 and r<12));set(j1,1,back,r>=10 and r<12);set(j1,1,'A',r<3 or (r>=10 and r<12));set(j1,1,'B',r<3 or(r>=10 and r<12));set(j1,1,'C',r>=10 and r<12)
 end
 end)
end

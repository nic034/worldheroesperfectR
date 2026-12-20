-- Native two-player roster-pair entry probe. The host verifies the ROM and
-- read-only hardware observer. No combat state, result, life or timer is forced.
return function(h)
  local mem = h.mem
  local p1 = assert(tonumber(os.getenv('WHPR_PAIR_P1')))
  local p2 = assert(tonumber(os.getenv('WHPR_PAIR_P2')))
  local mode = assert(os.getenv('WHPR_PAIR_MODE'))
  assert(p1 >= 1 and p1 <= 19 and p2 >= 1 and p2 <= 19)
  assert(mode == 'normal' or mode == 'dm')

  local taps, selector, speed_seen, first_fight = {}, nil, false, nil
  local consecutive, total, completed, failure = 0, 0, false, nil
  local start_bank, start_stage
  _G.whpr_pairwise_taps = taps
  local function value(addr) return mem:read_u8(addr) end
  local function finish(reason)
    if completed then return end
    completed = true
    local status = not failure and reason == 'complete' and selector and first_fight
      and consecutive >= 180 and 'PASS' or 'FAIL'
    print(('PAIR_RESULT p1=%d p2=%d mode=%s stage=%02x bank=%d first=%d '
      .. 'consecutive=%d total=%d frame=%d reason=%s status=%s'):
      format(p1,p2,mode,start_stage or 0xff,start_bank or 0xff,first_fight or 0,
        consecutive,total,h.frame(),failure or reason,status))
    h.m:exit()
  end

  for slot = 0, 1 do
    local addr = 0x106004 + 0x100*slot
    taps[#taps+1] = mem:install_write_tap(addr,addr+1,'pair-character-'..slot,function(_,data,mask)
      if mask & 0xff00 == 0 or h.cpu.state.CURPC.value ~= 0x1d7b4 + 6*slot then return end
      local id = slot == 0 and p1 or p2
      print(('PAIR_SELECT frame=%d slot=%d fighter=%d'):format(h.frame(),slot+1,id))
      return (data & 0xff) | (id << 8)
    end)
  end
  taps[#taps+1] = mem:install_write_tap(0x10e204,0x10e205,'pair-mode',function()
    if selector or h.cpu.state.CURPC.value ~= 0x24220a then return end
    selector = h.frame()
    if mode == 'dm' then
      -- 0x1C is a non-trap arena; this probes pair compatibility, not traps.
      mem:write_u8(0x105f7e,0xa5)
      mem:write_u8(0x105f7f,0x1c)
      h.p1(selector+60,'Right',8)
      h.p2(selector+70,'Right',8)
    end
    h.p1(selector+100,'A',8)
    h.p2(selector+120,'A',8)
    print('PAIR_MODE frame=' .. selector)
  end)

  if not h.aes then for _, f in ipairs({480,520,560,600}) do h.coin(f) end end
  for k=0,8 do h.start1(500+k*60,8) end
  h.start2(1000,8)
  h.start2(1060,8)
  for k=0,30 do
    local f=1100+k*40
    h.at(f,function()
      if selector or speed_seen or first_fight then return end
      h.p1(f+1,'A',8)
      h.p2(f+21,'A',8)
    end)
  end

  emu.register_frame_done(function()
    local f=h.frame()
    if value(0x105f81)==1 then speed_seen=true end
    if f >= 5000 then finish('deadline'); return end
    local phase,lock,result=value(0x10b004),value(0x10c120),value(0x10c1da)
    local c1,c2=value(0x106004),value(0x106104)
    local bank,stage=value(0x105f02),value(0x10b005)
    local mode_ok=value(0x105f00)==(mode=='dm' and 1 or 0) and
      (mode=='normal' and bank==0 and stage<0x15 or
       mode=='dm' and bank==2 and stage==0x1c)
    local combat=selector and c1==p1 and c2==p2 and mode_ok and
      value(0x10b408)==3 and phase==2 and lock==0 and result==0
    if first_fight and phase==0 then
      failure='unexpected_title_or_reset'; finish('unexpected_title_or_reset'); return
    end
    if first_fight and (c1~=p1 or c2~=p2 or not mode_ok or stage~=start_stage) then
      failure='fighter_mode_or_bank_changed'; finish('fighter_mode_or_bank_changed'); return
    end
    if combat then
      if not first_fight then
        first_fight,start_bank,start_stage=f,bank,stage
        print(('PAIR_FIGHT frame=%d p1=%d p2=%d mode=%s stage=%02x bank=%d players=%d'):
          format(f,c1,c2,mode,stage,bank,value(0x10b408)))
      end
      total=total+1
      consecutive=consecutive+1
      if consecutive==180 then finish('complete') end
    else
      if first_fight and consecutive>0 then
        failure='combat_interrupted'; finish('combat_interrupted')
      end
      consecutive=0
    end
  end)
end

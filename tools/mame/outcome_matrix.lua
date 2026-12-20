-- Accelerated result-path fixture for one existing fighter, side, mode and outcome.
-- Selection uses controller inputs plus the same character-write tap as frame_probe.lua.
-- It never installs a new combat routine or writes a result/loser flag.
return function(h)
  local mem = h.mem
  local fighter = assert(tonumber(os.getenv('WHPR_MATRIX_FIGHTER')))
  local side = assert(tonumber(os.getenv('WHPR_MATRIX_SIDE')))
  local mode = assert(os.getenv('WHPR_MATRIX_MODE'))
  local outcome = assert(os.getenv('WHPR_MATRIX_OUTCOME'))
  local target = fighter == 16 and 1 or 16
  assert(fighter >= 1 and fighter <= 19 and (side == 1 or side == 2))
  assert(mode == 'normal' or mode == 'dm')
  assert(outcome == 'win' or outcome == 'loss' or outcome == 'draw' or outcome == 'timeout')
  local expected_loser
  if outcome == 'win' then expected_loser = 3-side
  elseif outcome == 'loss' or outcome == 'timeout' then expected_loser = side
  else expected_loser = mode == 'dm' and 3 or 0 end
  local wanted_rounds = mode == 'normal' and outcome ~= 'draw' and 2 or 1
  local taps, selector, speed_seen, first_fight = {}, nil, false, nil
  local round, round_start, streak, injected, counted = 1, nil, 0, nil, false
  local results, final_result, fight_frames, timer_zero, count_fe, count_fd = {}, nil, 0, false, false, false
  local post_checkpoint = false
  local errors = {}
  _G.whpr_outcome_matrix_taps = taps
  local function value(addr) return mem:read_u8(addr) end
  local function problem(msg) errors[#errors+1] = msg end
  local function finish(reason)
    if final_result == -1 then return end
    local observed = #results
    if reason ~= 'complete' then problem(reason) end
    if not selector then problem('mode selector not observed') end
    if not first_fight then problem('selected fighter/side/mode not observed in combat') end
    if observed ~= wanted_rounds then problem('round result count mismatch') end
    if outcome == 'timeout' and not timer_zero then problem('timer did not tick to zero') end
    if mode == 'dm' and outcome ~= 'timeout' and (not count_fe or not count_fd) then
      problem('Death Match fall count did not run')
    end
    if final_result and final_result > 0 and h.frame()-final_result < 240 then
      problem('post-result observation window incomplete')
    end
    if not post_checkpoint then problem('post-result phase checkpoint missing') end
    print(('MATRIX_RESULT fighter=%d target=%d side=%d mode=%s outcome=%s rounds=%d/%d '
      .. 'fight_frames=%d post=%s result=%d phase=%d players=%d reason=%s status=%s'):
      format(fighter,target,side,mode,outcome,observed,wanted_rounds,fight_frames,
        tostring(post_checkpoint),value(0x10c1da),value(0x10b004),value(0x10b408),
        reason,#errors == 0 and 'PASS' or 'FAIL'))
    for _, error in ipairs(errors) do print('MATRIX_ERROR ' .. error) end
    final_result = -1
    h.m:exit()
  end

  -- The game writes both selected IDs after the native character cursor closes.
  for slot = 0, 1 do
    local addr = 0x106004 + 0x100*slot
    taps[#taps+1] = mem:install_write_tap(addr,addr+1,'matrix-character-'..slot,function(_,data,mask)
      if mask & 0xff00 == 0 or h.cpu.state.CURPC.value ~= 0x1d7b4 + 6*slot then return end
      local id = slot == side-1 and fighter or target
      print(('MATRIX_SELECT frame=%d slot=%d fighter=%d'):format(h.frame(),slot+1,id))
      return (data & 0xff) | (id << 8)
    end)
  end
  taps[#taps+1] = mem:install_write_tap(0x10e204,0x10e205,'matrix-mode',function()
    if selector or h.cpu.state.CURPC.value ~= 0x24220a then return end
    selector = h.frame()
    if mode == 'dm' then
      -- 0x1C is the trap-free Death Match arena; the trap outcome has a separate fixture.
      mem:write_u8(0x105f7e,0xa5)
      mem:write_u8(0x105f7f,0x1c)
      h.p1(selector+60,'Right',8)
      h.p2(selector+70,'Right',8)
    end
    h.p1(selector+100,'A',8)
    h.p2(selector+120,'A',8)
    print('MATRIX_MODE frame=' .. selector)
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
    if f >= 7500 then finish('frame deadline'); return end
    local phase,lock,result,loser = value(0x10b004),value(0x10c120),value(0x10c1da),value(0x10c130)
    local c1,c2 = value(0x106004),value(0x106104)
    local id_ok = (side==1 and c1==fighter and c2==target) or
                  (side==2 and c2==fighter and c1==target)
    local mode_ok = value(0x105f00) == (mode=='dm' and 1 or 0) and
                    (mode=='normal' and value(0x105f02)==0 or mode=='dm' and
                     value(0x105f02)==2 and value(0x10b005)==0x1c)
    local fighting = selector and id_ok and mode_ok and value(0x10b408)==3 and
                     phase==2 and lock==0 and result==0
    if first_fight and phase==0 and not post_checkpoint then
      problem('unexpected reset or title transition before result checkpoint')
      finish('reset before checkpoint')
      return
    end
    if fighting then
      if not first_fight then
        first_fight=f
        print(('MATRIX_FIGHT frame=%d c1=%d c2=%d mode=%d bank=%d stage=%02x'):
          format(f,c1,c2,value(0x105f00),value(0x105f02),value(0x10b005)))
      end
      fight_frames=fight_frames+1
      if not round_start then
        round_start=f
        print(('MATRIX_ROUND frame=%d index=%d life=%02x/%02x timer=%04x'):
          format(f,round,value(0x10600c),value(0x10610c),
            mode=='dm' and mem:read_u16(0x105f04) or value(0x10c109)))
      end
      if not injected then streak=streak+1 end
      if not injected and streak>=120 then
        local victim=outcome=='win' and 3-side or side
        local life= victim==1 and 0x10600c or 0x10610c
        if outcome=='draw' then
          mem:write_u8(0x10600c,0xff)
          mem:write_u8(0x10610c,0xff)
          if mode=='dm' then
            mem:write_u8(0x106026,2)
            mem:write_u8(0x106126,2)
          end
        elseif outcome=='timeout' then
          mem:write_u8(life,0x40)
          if mode=='dm' then mem:write_u16(0x105f04,1)
          else mem:write_u8(0x10c109,1) end
        else
          mem:write_u8(life,0xff)
          if mode=='dm' then mem:write_u8(victim==1 and 0x106026 or 0x106126,2) end
        end
        injected=f
        print(('MATRIX_FIXTURE frame=%d round=%d type=%s victim=%d'):
          format(f,round,outcome,victim))
      end
    elseif not injected and not counted then
      -- A paused intro, trap freeze, selector, or reset cannot satisfy active coverage.
      round_start=nil
      streak=0
    end
    if injected and outcome=='timeout' and
       (mode=='dm' and mem:read_u16(0x105f04)==0 or mode=='normal' and value(0x10c109)==0) then
      timer_zero=true
    end
    if injected and mode=='dm' and outcome~='timeout' then
      if value(0x105f06)==0xfe then count_fe=true end
      if value(0x105f06)==0xfd then count_fd=true end
    end
    if injected and not counted and result==3 then
      counted=true
      if loser~=expected_loser then problem(('round %d loser=%d expected=%d'):format(round,loser,expected_loser)) end
      results[#results+1]={round=round,frame=f,loser=loser}
      print(('MATRIX_ROUND_RESULT frame=%d round=%d loser=%d result=%d'):
        format(f,round,loser,result))
      if #results==wanted_rounds then final_result=f end
    end
    if counted and #results<wanted_rounds and result==0 and lock==0 and phase==2 and
       value(0x10c109)==0x99 and value(0x10600c)==0xc0 and value(0x10610c)==0xc0 then
      round=round+1
      counted=false
      injected=nil
      round_start=f
      streak=0
      print(('MATRIX_NEXT_ROUND frame=%d round=%d'):format(f,round))
    end
    if final_result and final_result>0 then
      if mode=='dm' then
        if result>=5 and result<=7 and phase>=2 then post_checkpoint=true end
      elseif outcome=='draw' then
        if result==0 and phase==2 and lock==0 and value(0x10600c)==0xc0 and
           value(0x10610c)==0xc0 and value(0x10c109)>=0x98 then post_checkpoint=true end
      elseif phase==3 and value(0x10b408)==(expected_loser==1 and 2 or 1) then
        post_checkpoint=true
      end
      if f-final_result >= (mode=='normal' and outcome=='draw' and 500 or 300) then
        finish('complete')
      end
    end
  end)
end

-- Full-life, input-only natural gameplay observer. Never writes emulated RAM,
-- life, timer, fall counters, stage selector, fighter IDs or result flags.
-- The separate Python gate verifies the native lifecycle evidence.
return function(h)
  local mem=h.mem
  local p1=assert(tonumber(os.getenv('WHPR_NATURAL_P1')))
  local p2=assert(tonumber(os.getenv('WHPR_NATURAL_P2') or '0'))
  local mode=assert(os.getenv('WHPR_NATURAL_MODE'))
  local speed=assert(os.getenv('WHPR_DECOR_SPEED'))
  local goal=assert(os.getenv('WHPR_NATURAL_GOAL'))
  local limit=assert(tonumber(os.getenv('WHPR_NATURAL_LIMIT')))
  assert(p1>=1 and p1<=19 and p2>=0 and p2<=19)
  assert(mode=='normal' or mode=='dm'); assert(speed=='standard' or speed=='turbo')
  assert(goal=='match' or goal=='continue' or goal=='campaign')
  assert(p2==0 or goal=='match'); assert(limit>=20000)
  -- Death Match uses the shared native life pool (0x77 per side);
  -- Normal uses the native independent 0xC0 bars. See b2code.s / B2_LIFE.
  local full_life=mode=='dm' and 0x77 or 0xc0
  local players=p2==0 and 1 or 3
  local expected_speed=speed=='turbo' and 0xa5 or 0
  local banks={[0x15]=2,[0x16]=3,[0x17]=4,[0x18]=4,[0x19]=5,[0x1a]=6,[0x1b]=5,[0x1c]=2}
  local joy={h.J1(),h.J2()}; local send={h.p1,h.p2}
  local targets={p1,p2}; local directions={'Up','Down','Left','Right'}
  local addresses={0x1e462,0x1e476,0x1e48a,0x1e49e}
  local handles={}; h.natural_gameplay_handles=handles
  local round=nil; local rounds,matches=0,0; local match=nil; local pending=nil
  local last_match=nil; local last_result=0; local last_phase=''; local finished=false; local was_fighting=false
  local cursor_frame,mode_frame,selection=0,0,0; local chosen={false,false}; local move={0,0}
  local last_start,last_ui=-1000,-1000; local continuing=false; local continue_count=0
  local continue_match=0; local continue_seen_frame=0; local continue_resume_frame=0
  local ending_frame,ending_frames,over_frame,over_frames,title_transition,title_frame=0,0,0,0,0,0
  local exception_seen,reset_seen=false,false; local counts={}
  local final_win=false
  local function value(a) return mem:read_u8(a) end
  local function timer() return mode=='dm' and mem:read_u16(0x105f04) or value(0x10c109) end
  local function event(tag,details)
    print(('NATURAL_EVENT event=%s frame=%d %s'):format(tag,h.frame(),details or ''))
  end
  local dir=assert(debug.getinfo(1,'S').source:sub(2):match('^(.*[/\\])'))
  local video=os.getenv('WHPR_NATURAL_VIDEO')=='1' and dofile(dir..'natural_video.lua')(h) or nil
  local exceptions=dofile(dir..'hardware_exceptions.lua')(h,function(code,fields,state,amount)
    if code=='OBSERVER_ERROR' or code:match('^CPU_') then
      exception_seen=true; event('fault',('code=%s pc=%06x count=%d'):format(code,state.pc or 0,amount or 1))
    end
  end,counts)
  local keys={'Left','Right','Up','Down','A','B','C','D'}
  local function release()
    for i=1,(p2==0 and 1 or 2) do for _,k in ipairs(keys) do joy[i]['P'..i..' '..k]:set_value(0) end end
  end
  local function finish(status,reason,stopping)
    if finished then return end
    finished=true; release()
    local e=exceptions.finish()
    if exception_seen or reset_seen or not e.healthy or e.observer_errors~=0 or counts.cpu_exceptions~=0 or
       not e.startup_closed or e.last_poll_frame<h.frame()-1 then
      status,reason='FAIL','observer_or_reset'
    end
    print(('NATURAL_RESULT status=%s reason=%s goal=%s mode=%s speed=%s p1=%d p2=%d rounds=%d matches=%d continues=%d ending_frames=%d game_over_frames=%d frame=%d exceptions=%d reset=%d'):format(
      status,reason,goal,mode,speed,p1,p2,rounds,matches,continue_count,ending_frames,over_frames,h.frame(),counts.cpu_exceptions or -1,reset_seen and 1 or 0))
    if not stopping then h.m:exit() end
  end
  local function path(id,target)
    local q,seen,i={{id,{}}},{[id]=true},1
    while i<=#q do
      local node=q[i];i=i+1
      if node[1]==target then return node[2] end
      for k,a in ipairs(addresses) do
        local next_id=value(a+node[1])
        if next_id>=1 and next_id<=19 and not seen[next_id] then
          local steps={table.unpack(node[2])};steps[#steps+1]=directions[k]
          q[#q+1]={next_id,steps};seen[next_id]=true
        end
      end
    end
  end
  local function start_session(f,with_p2)
    if not h.aes then h.coin(f); if with_p2 then h.coin(f+12) end end
    h.start1(f+30,8)
    if with_p2 then h.start2(f+60,8) end
  end
  handles.cursor=mem:install_write_tap(0x10b070,0x10b071,'natural_cursor',function()
    if h.cpu.state.CURPC.value~=0x1e1a6 or (cursor_frame~=0 and not continuing) then return end
    cursor_frame=h.frame();mode_frame=0;selection=selection+1
    chosen={false,false};move={0,0}; continuing=false
    event('cursor',('selection=%d'):format(selection))
  end)
  handles.mode=mem:install_write_tap(0x10e204,0x10e205,'natural_mode',function()
    if mode_frame~=0 or cursor_frame==0 or h.cpu.state.CURPC.value~=0x24220a then return end
    mode_frame=h.frame();local current=selection
    event('mode',('selection=%d'):format(selection))
    -- Use the observed selector bits and input presses, not forced choice writes.
    local function confirm(attempt)
      if finished or selection~=current then return end
      local wanted=mode=='dm' and players or 0
      local actual=value(0x10c555)&players
      if actual==wanted then
        h.p1(h.frame()+3,'A',8); if p2~=0 then h.p2(h.frame()+13,'A',8) end
      elseif attempt>=6 then finish('INCOMPLETE','mode_input_unconfirmed')
      else
        for i=1,(p2==0 and 1 or 2) do
          local bit=1<<(i-1)
          if actual&bit~=wanted&bit then send[i](h.frame()+5,mode=='dm' and 'Right' or 'Left',8) end
        end
        h.at(h.frame()+35,function() confirm(attempt+1) end)
      end
    end
    h.at(mode_frame+90,function() confirm(1) end)
  end)
  handles.reset=emu.add_machine_reset_notifier(function() reset_seen=true end)
  handles.stop=emu.add_machine_stop_notifier(function()
    if not finished then finish('INCOMPLETE','machine_stopped',true) end
  end)
  local function drive(i,f,passive)
    local k='P'..i..' '
    for _,button in ipairs(keys) do joy[i][k..button]:set_value(0) end
    if passive then return end
    local own=mem:read_u16(i==1 and 0x100002 or 0x100102)
    local other=mem:read_u16(i==1 and 0x100102 or 0x100002)
    local toward=own<other and 'Right' or 'Left'
    local away=toward=='Right' and 'Left' or 'Right'
    -- Deterministic varied directional/attack/guard/jump inputs; not a claim
    -- that this simple bot is competent enough to beat every CPU opponent.
    local t=(f+17*i)%240
    if t<125 then joy[i][k..toward]:set_value(1)
    elseif t<160 then joy[i][k..away]:set_value(1)
    elseif t<188 then joy[i][k..'Up']:set_value(1);joy[i][k..toward]:set_value(1)
    else joy[i][k..'Down']:set_value(1) end
    if t<125 or t>=160 then
      joy[i][k..'A']:set_value((f+3*i)%13<4 and 1 or 0)
      joy[i][k..'B']:set_value((f+5*i)%19<5 and 1 or 0)
      joy[i][k..'C']:set_value((f+7*i)%23<5 and 1 or 0)
      joy[i][k..'D']:set_value((f+11*i)%37<4 and 1 or 0)
    end
  end
  local function checkpoint(tag)
    if not pending then return end
    event('checkpoint',('match=%d kind=%s state=%d bank=%d stage=%02x result=%d players=%d life1=%d life2=%d timer=%x fighter=%d opponent=%d speed=%02x'):format(pending.id,tag,value(0x10b004),value(0x105f02),value(0x10b005),value(0x10c1da),value(0x10b408),value(0x10600c),value(0x10610c),timer(),value(0x106004),value(0x106104),value(0x105f80)))
    last_match=pending;pending=nil
  end
  emu.register_frame_done(function()
    if finished then return end
    local f=h.frame()
    if f==500 or f%60==0 then exceptions.sample() end
    if reset_seen or exception_seen then finish('FAIL','observer_or_reset');return end
    if f>=limit then finish('INCOMPLETE','frame_budget');return end
    local state,bank,stage,lock,result,active_players=value(0x10b004),value(0x105f02),value(0x10b005),value(0x10c120),value(0x10c1da),value(0x10b408)
    local fighter,opponent=value(0x106004),value(0x106104)
    local life1,life2= value(0x10600c),value(0x10610c)
    local clock=timer()
    local phase=('%d/%d/%d/%d'):format(state,bank,result,active_players)
    if phase~=last_phase then event('phase',('state=%d bank=%d stage=%02x result=%d players=%d'):format(state,bank,stage,result,active_players));last_phase=phase end
    if cursor_frame==0 and f>=500 then
      if active_players<players and f-last_start>=180 then last_start=f;start_session(f+1,p2~=0) end
      if f-last_ui>=45 then last_ui=f;h.p1(f+1,'A',8);if p2~=0 then h.p2(f+11,'A',8) end end
    elseif mode_frame==0 and cursor_frame>0 and f>=cursor_frame+40 then
      if p2~=0 and active_players~=players and f-last_start>=180 then
        last_start=f;if not h.aes then h.coin(f+1) end;h.start2(f+30,8)
      end
      for i=1,(p2==0 and 1 or 2) do
        if not chosen[i] and f>=move[i] then
          local id=value(0x10b06f+i)
          if id>=1 and id<=19 then
            if id==targets[i] then chosen[i]=true;send[i](f+1,'A',8)
            else local steps=path(id,targets[i]);if not steps or #steps==0 then finish('INCOMPLETE','cursor_unreachable');return end
              send[i](f+1,steps[1],3);move[i]=f+14 end
          end
        end
      end
    end
    local valid_mode=value(0x105f00)==(mode=='dm' and 1 or 0) and
      ((mode=='normal' and bank==0 and stage<=0x0b) or (mode=='dm' and banks[stage]==bank))
    local fighting=mode_frame>0 and state==2 and lock==0 and result==0 and active_players==players
    if fighting and not round then
      if not valid_mode or fighter~=p1 or (p2~=0 and opponent~=p2) or value(0x105f80)~=expected_speed then
        finish('FAIL','wrong_fighter_mode_speed_bank');return
      end
      if life1~=full_life or life2~=full_life or (mode=='normal' and not (clock>=0x98 and clock<=0x99)) or
         (mode=='dm' and not (clock>=0x198 and clock<=0x200)) then
        event('start_rejected',('life1=%d life2=%d timer=%x stage=%02x bank=%d lock=%d'):format(life1,life2,clock,stage,bank,lock))
        finish('INCOMPLETE','full_life_start_not_observed');return
      end
      if pending then
        checkpoint('next_full_round')
        if goal=='match' and f-last_match.frame>=120 then finish('PASS','complete_match');return end
        if goal=='continue' and continue_resume_frame>0 and last_match.id>continue_match and f-last_match.frame>=120 then finish('PASS','complete_continue');return end
      end
      if continue_count>0 and continue_resume_frame==0 and f>continue_seen_frame then
        continue_resume_frame=f; event('continue_resume',('number=%d'):format(continue_count))
      end
      if not match then match={id=matches+1,p1wins=0,p2wins=0,stage=stage,opponent=opponent} end
      if match.stage~=stage or match.opponent~=opponent then finish('FAIL','match_changed_before_completion');return end
      round={id=rounds+1,start=f,active=0,stage=stage,bank=bank,opponent=opponent,
             initial_timer=clock,min_timer=clock,min1=life1,min2=life2,changed=false}
      if video then video.begin(round.id,stage,bank,mode=='dm') end
      event('round_start',('round=%d match=%d fighter=%d opponent=%d stage=%02x bank=%d life1=%d life2=%d timer=%x players=%d speed=%02x'):format(round.id,match.id,fighter,opponent,stage,bank,life1,life2,clock,active_players,expected_speed))
    end
    if fighting and round then
      if not valid_mode or stage~=round.stage or bank~=round.bank or fighter~=p1 or opponent~=round.opponent or value(0x105f80)~=expected_speed then
        finish('FAIL','combat_identity_changed');return end
      round.active=round.active+1
      if video then video.tick() end
      round.min_timer=math.min(round.min_timer,clock);round.min1=math.min(round.min1,life1);round.min2=math.min(round.min2,life2)
      round.changed=round.changed or life1~=full_life or life2~=full_life
      drive(1,round.active,goal=='continue' and continue_count==0)
      if p2~=0 then drive(2,round.active,false) end
      was_fighting=true
    elseif was_fighting then release();was_fighting=false end
    if round and result==3 and last_result~=3 then
      local loser=value(0x10c130)
      if loser>3 then finish('FAIL','invalid_native_loser');return end
      round.min_timer=math.min(round.min_timer,clock);rounds=rounds+1
      if video then video.finish(round.active) end
      event('round_end',('round=%d match=%d loser=%d active=%d duration=%d timer_min=%x life1_min=%d life2_min=%d damaged=%d'):format(round.id,match.id,loser,round.active,f-round.start,round.min_timer,round.min1,round.min2,round.changed and 1 or 0))
      if loser==2 then match.p1wins=match.p1wins+1 elseif loser==1 then match.p2wins=match.p2wins+1 end
      local needed=(mode=='dm' or (p2==0 and stage==0x0a)) and 1 or 2
      local winner=match.p1wins>=needed and 1 or match.p2wins>=needed and 2 or 0
      local complete=winner~=0 or mode=='dm' -- DM draws also terminate a match.
      if complete then
        matches=matches+1
        event('match_end',('match=%d winner=%d rounds=%d opponent=%d stage=%02x p1wins=%d p2wins=%d'):format(match.id,winner,rounds,match.opponent,match.stage,match.p1wins,match.p2wins))
        pending={id=match.id,winner=winner,opponent=match.opponent,stage=match.stage,frame=f}
        if winner==1 and match.opponent==18 and (mode=='dm' or match.stage==0x0b) then final_win=true end
        match=nil
      end
      round=nil
    end
    last_result=result
    -- Native post-result checkpoints; no assertion that a round-end flag
    -- alone means the match completed or the next scene rendered.
    if pending and f>pending.frame then
      if state==9 then checkpoint('continue_prompt')
      -- State 7 is also a native Death Match result/ladder handoff while
      -- the arena bank is still active. Only the final boss and bank-0
      -- scene can be an ending checkpoint.
      elseif state==7 and final_win and bank==0 and (mode=='normal' or active_players==0) then checkpoint('ending')
      elseif p2~=0 and pending.winner~=0 and (state==1 or state==3) and active_players==pending.winner then checkpoint('versus_result') end
    end
    if goal=='match' and last_match and f-last_match.frame>=120 then finish('PASS','complete_match');return end
    if state==9 and p2==0 and matches>0 and last_match and last_match.winner==2 and goal~='match' then
      if continue_match~=last_match.id then
        continue_count=continue_count+1;continue_match=last_match.id;continue_seen_frame=f;continue_resume_frame=0
        continuing=true;event('continue_prompt',('number=%d match=%d'):format(continue_count,continue_match))
      end
      if f-continue_seen_frame>=30 and f-last_start>=120 then last_start=f;start_session(f+1,false) end
    end
    if goal=='continue' and continue_resume_frame>0 and last_match and last_match.id>continue_match and f-last_match.frame>=120 then
      finish('PASS','complete_continue');return
    end
    if goal=='campaign' and final_win then
      if state==7 and (ending_frame>0 or (bank==0 and (mode=='normal' or active_players==0))) then
        if ending_frame==0 then ending_frame=f;event('ending','bank='..bank) end
        if bank~=0 then finish('FAIL','ending_wrong_bank');return end
        ending_frames=ending_frames+1
      elseif state==5 and ending_frame>0 then
        if over_frame==0 then over_frame=f;event('game_over','bank='..bank) end
        over_frames=over_frames+1
      elseif state==15 and over_frame>0 and title_transition==0 then title_transition=f;event('title_transition','state=15')
      elseif state==0 and active_players==0 and title_transition>0 and title_frame==0 then title_frame=f;event('title','state=0') end
      if title_frame>0 and f>=title_frame+120 then
        if state~=0 or active_players~=0 or ending_frames<5000 or over_frames<300 or matches<12 then finish('INCOMPLETE','ending_coverage');return end
        finish('PASS','complete_campaign');return
      end
    end
    if state==0 and active_players==0 and title_transition==0 then
      if round or pending then finish('FAIL','unexpected_title_before_checkpoint');return end
      if rounds>0 and goal~='match' then finish('INCOMPLETE','campaign_returned_to_title');return end
    end
  end)
end

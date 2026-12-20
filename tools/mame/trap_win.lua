-- Accelerated third-fall WIN, completed by an actual Death Match saw hit.
-- The first qualifying trap attack arms life=5/falls=2 immediately before B2_DMG.
-- Result and loser flags are never written by the fixture.
return function(h)
  local mem,cpu=h.mem,h.cpu
  local fighter=assert(tonumber(os.getenv('WHPR_MATRIX_FIGHTER')))
  local side=assert(tonumber(os.getenv('WHPR_MATRIX_SIDE')))
  local stage=assert(tonumber(os.getenv('WHPR_MATRIX_STAGE') or '16',16))
  assert(fighter>=1 and fighter<=19 and (side==1 or side==2))
  assert(stage==0x16)
  local target=fighter==16 and 1 or 16
  local bank=3
  local victim_side=3-side
  local victim=0x106000+(victim_side-1)*0x100
  local taps,selector,speed_seen,first_fight={},nil,false,nil
  local streak,armed,hit,ko,fall,fe,fd,first_result,post=0,false,false,false,false,false,false,nil,false
  local errors={}
  _G.whpr_outcome_trap_taps=taps
  local function value(addr) return mem:read_u8(addr) end
  local function problem(msg) errors[#errors+1]=msg end
  local function finish(reason)
    if first_result == -1 then return end
    if reason~='complete' then problem(reason) end
    if not selector or not first_fight then problem('selection or fight entry missing') end
    if not armed or not hit or not ko or not fall or not fe or not fd then
      problem('trap hit, damage, third fall, or count chain incomplete')
    end
    if not first_result or first_result<1 or not post then problem('result or post checkpoint missing') end
    if not (value(0x10b004)==2 and value(0x10c1da)==5 and value(0x10b408)==3) then
      problem('final Death Match result state missing')
    end
    print(('MATRIX_TRAP_RESULT fighter=%d target=%d side=%d victim=%d route=win stage=%02x bank=%d '
       ..'armed=%s damage=%s ko=%s fall=%s fe=%s fd=%s post=%s loser=%d '
       ..'phase=%d result=%d reason=%s status=%s'):
       format(fighter,target,side,victim_side,stage,bank,tostring(armed),tostring(hit),tostring(ko),
         tostring(fall),tostring(fe),tostring(fd),tostring(post),value(0x10c130),
         value(0x10b004),value(0x10c1da),reason,#errors==0 and 'PASS' or 'FAIL'))
    for _,error in ipairs(errors) do print('MATRIX_TRAP_ERROR '..error) end
    first_result=-1
    h.m:exit()
  end

  for slot=0,1 do
    local addr=0x106004+0x100*slot
    taps[#taps+1]=mem:install_write_tap(addr,addr+1,'trap-matrix-character-'..slot,function(_,data,mask)
      if mask&0xff00==0 or cpu.state.CURPC.value~=0x1d7b4+6*slot then return end
      local id=slot==side-1 and fighter or target
      print(('MATRIX_TRAP_SELECT frame=%d slot=%d fighter=%d'):format(h.frame(),slot+1,id))
      return (data&0xff)|(id<<8)
    end)
  end
  taps[#taps+1]=mem:install_write_tap(0x10e204,0x10e205,'trap-matrix-mode',function()
    if selector or cpu.state.CURPC.value~=0x24220a then return end
    selector=h.frame()
    mem:write_u8(0x105f7e,0xa5)
    mem:write_u8(0x105f7f,stage)
    h.p1(selector+60,'Right',8)
    h.p2(selector+70,'Right',8)
    h.p1(selector+100,'A',8)
    h.p2(selector+120,'A',8)
    print('MATRIX_TRAP_MODE frame='..selector)
  end)
  if not h.aes then for _,f in ipairs({480,520,560,600}) do h.coin(f) end end
  for k=0,8 do h.start1(500+k*60,8) end
  h.start2(1000,8);h.start2(1060,8)
  for k=0,30 do
    local f=1100+k*40
    h.at(f,function()
      if selector or speed_seen or first_fight then return end
      h.p1(f+1,'A',8);h.p2(f+21,'A',8)
    end)
  end
  local function fighting()
    local c1,c2=value(0x106004),value(0x106104)
    local ids=(side==1 and c1==fighter and c2==target) or
              (side==2 and c2==fighter and c1==target)
    return selector and ids and value(0x10b408)==3 and value(0x10b004)==2 and
           value(0x10c120)==0 and value(0x10c1da)==0 and value(0x105f00)==1 and
           value(0x105f02)==bank and value(0x10b005)==stage
  end
  taps[#taps+1]=mem:install_write_tap(victim+0x50,victim+0x51,'trap-matrix-attack',function(_,data,mask)
    local pc=cpu.state.CURPC.value
    if mask==0xffff and pc>=0x2f8800 and pc<0x2fa000 and data>=0x990 and data<=0x993 then
      print(('MATRIX_TRAP_CANDIDATE frame=%d attack=%04x streak=%d active=%s'):
        format(h.frame(),data,streak,tostring(fighting())))
    end
    if armed or streak<120 or not fighting() or mask~=0xffff or
       pc<0x2f8800 or pc>=0x2fa000 or data<0x990 or data>0x993 then return end
    local before=value(victim+0x0c)
    if before==0 or before==0xff then return end
    mem:write_u8(victim+0x0c,5)
    mem:write_u8(victim+0x26,2)
    armed=true
    print(('MATRIX_TRAP_FIXTURE frame=%d victim=%d attack=%04x pc=%06x before=%02x life=05 falls=2'):
      format(h.frame(),victim_side,data,pc,before))
  end)
  taps[#taps+1]=mem:install_write_tap(0x105f08,0x105f09,'trap-matrix-damage',function(_,data,mask)
    local pc=cpu.state.CURPC.value
    if not armed or hit or mask&0xff==0 or data&0xff==0 or pc<0x2f8800 or pc>=0x2fa000 then return end
    local attack=mem:read_u16(victim+0x50)
    if attack<0x990 or attack>0x993 then return end
    hit=true
    print(('MATRIX_TRAP_DAMAGE frame=%d attack=%04x amount=%d pc=%06x'):
      format(h.frame(),attack,data&0xff,pc))
  end)
  taps[#taps+1]=mem:install_write_tap(victim+0x0c,victim+0x0d,'trap-matrix-life',function(_,data,mask)
    if not hit or ko or mask&0xff00==0 or data>>8~=0xff then return end
    ko=true
    print(('MATRIX_TRAP_KO frame=%d pc=%06x'):format(h.frame(),cpu.state.CURPC.value))
  end)
  taps[#taps+1]=mem:install_write_tap(victim+0x26,victim+0x27,'trap-matrix-fall',function(_,data,mask)
    if not ko or fall or mask&0xff00==0 or data>>8~=3 then return end
    fall=true
    print(('MATRIX_TRAP_FALL frame=%d count=3'):format(h.frame()))
  end)
  emu.register_frame_done(function()
    local f=h.frame()
    if value(0x105f81)==1 then speed_seen=true end
    if f>=9000 then finish('frame deadline');return end
    local active=fighting()
    if first_fight and f%500==0 then
      print(('MATRIX_TRAP_STATE frame=%d active=%s streak=%d phase=%d lock=%02x result=%02x '
        ..'life=%02x/%02x falls=%d/%d x=%04x/%04x'):
        format(f,tostring(active),streak,value(0x10b004),value(0x10c120),value(0x10c1da),
          value(0x10600c),value(0x10610c),value(0x106026),value(0x106126),
          mem:read_u16(0x100002),mem:read_u16(0x100102)))
    end
    if first_fight and value(0x10b004)==0 then
      problem('unexpected reset during result observation')
      finish('reset during observation')
      return
    end
    if active then
      if not first_fight then
        first_fight=f
        local c1,c2=value(0x106004),value(0x106104)
        print(('MATRIX_TRAP_FIGHT frame=%d c1=%d c2=%d stage=%02x bank=%d'):
          format(f,c1,c2,stage,bank))
        -- Move the opponent toward the stage saw. Selected fighter stays live.
        for k=0,5 do
          local f0=f+392+k*220
          local player=victim_side==1 and h.p1 or h.p2
          player(f0,k%2==0 and 'Left' or 'Right',110)
          for attack=f0+112,f0+214,8 do player(attack,(attack//8)%2==0 and 'A' or 'B',3) end
        end
      end
      streak=streak+1
    elseif not armed then streak=0 end
    if armed and value(0x105f06)==0xfe then fe=true end
    if armed and value(0x105f06)==0xfd then fd=true end
    local result=value(0x10c1da)
    if not armed and result>=3 and result<=7 then
      finish('result before trap fixture')
      return
    end
    if armed and not first_result and result==3 then
      first_result=f
      local loser=value(0x10c130)
      local c1,c2=value(0x106004),value(0x106104)
      if not ((side==1 and c1==fighter and c2==target) or
              (side==2 and c2==fighter and c1==target)) or
         value(0x105f00)~=1 or value(0x105f02)~=bank or value(0x10b005)~=stage then
        problem('fighter, mode, bank, or stage changed at native result')
      end
      if loser~=victim_side then problem(('loser=%d expected=%d'):format(loser,victim_side)) end
      print(('MATRIX_TRAP_NATIVE_RESULT frame=%d loser=%d result=3'):format(f,loser))
    end
    if first_result and first_result>0 then
      if result>=5 and result<=7 and value(0x10b004)>=2 then post=true end
      if f-first_result>=300 then finish('complete') end
    end
  end)
end

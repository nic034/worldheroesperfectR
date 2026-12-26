-- Directed arena walks on the actual native Death Match ladder. Only the
-- existing stage diagnostic latch and an accelerated KO are injected.
-- Bank switching, result/announcement, IRQ and next fight are native.
return function(h)
  local mem,cpu,joy=h.mem,h.cpu,h.J1()
  local route={}
  for s in assert(os.getenv('WHPR_TRANSITION_ROUTE')):gmatch('%x%x') do route[#route+1]=assert(tonumber(s,16)) end
  assert(#route>=2 and #route<=12)
  local banks={[0x15]=2,[0x16]=3,[0x17]=4,[0x18]=4,[0x19]=5,[0x1a]=6,[0x1b]=5,[0x1c]=2}
  for _,s in ipairs(route) do assert(banks[s]) end
  local speed=assert(os.getenv('WHPR_DECOR_SPEED'))
  assert(speed=='standard' or speed=='turbo')
  local speedflag=speed=='turbo' and 0xa5 or 0
  local target=5 -- Janne, through native roster navigation
  local live=180
  local cur,confirmed,mode,move=0,false,0,0
  local fights,wins,active,prevlock,pending=0,0,0,0xff,nil
  local forced,finished,reset,exception=false,false,false,false
  local flags,metrics,irq_sample,bank_writes={},nil,nil,0
  local taps={}; h.transition_matrix_taps=taps
  local function event(tag,details) print(('DM_TRANSITION event=%s frame=%d %s'):format(tag,h.frame(),details or '')) end
  local dir=debug.getinfo(1,'S').source:sub(2):match('^(.*[/\\])')
  local counts={}
  local exc=dofile(dir..'hardware_exceptions.lua')(h,function(code,fields,state,amount)
    if code=='OBSERVER_ERROR' or code:match('^CPU_') then
      exception=true
      event('exception',('code=%s pc=%06x vector=%s opcode=%s count=%d'):format(code,state.pc or 0,tostring(fields and fields.vector),fields and fields.ir and ('%04x'):format(fields.ir) or 'unknown',amount or 1))
    end
  end,counts)
  local function release()
    for _,k in ipairs({'Left','Right','Up','Down','A','B','C','D'}) do joy['P1 '..k]:set_value(0) end
  end
  local function finish(reason)
    if finished then return end
    finished=true; release()
    local summary=exc.finish()
    if exception or not summary.healthy or summary.observer_errors~=0 or counts.cpu_exceptions~=0 then reason='native_exception' end
    if reset then reason='reset' end
    print(('DM_TRANSITION_RESULT %s reason=%s fights=%d wins=%d edges=%d exceptions=%d reset=%d bank_writes=%d'):format(reason and 'FAIL' or 'PASS',reason or 'none',fights,wins,math.max(0,#flags-1),counts.cpu_exceptions or -1,reset and 1 or 0,bank_writes))
    h.m:exit()
  end
  local function path(id)
    local q,seen,i={{id,{}}},{[id]=true},1
    while i<=#q do
      local n=q[i];i=i+1
      if n[1]==target then return n[2] end
      for k,row in ipairs({0x1e462,0x1e476,0x1e48a,0x1e49e}) do
        local nextid=mem:read_u8(row+n[1]); if nextid~=0 and not seen[nextid] then
          local p={table.unpack(n[2])};p[#p+1]=({'Up','Down','Left','Right'})[k];q[#q+1]={nextid,p};seen[nextid]=true
        end
      end
    end
  end
  for k=0,8 do h.start1(500+k*60,8) end
  if not h.aes then h.coin(480);h.coin(580) end
  for k=0,50 do local at=1100+k*40; h.at(at,function() if cur==0 then h.p1(at+1,'A',8) end end) end
  taps.cursor=mem:install_write_tap(0x10b070,0x10b071,'matrix_cursor',function()
    if cur==0 and cpu.state.CURPC.value==0x1e1a6 then cur=h.frame() end
  end)
  taps.mode=mem:install_write_tap(0x10e204,0x10e205,'matrix_mode',function()
    if mode==0 and cpu.state.CURPC.value==0x24220a then
      mode=h.frame(); h.p1(mode+90,'Right',8);h.p1(mode+125,'A',8)
    end
  end)
  taps.reset=emu.add_machine_reset_notifier(function() reset=true end)
  local function install_bank()
  taps.bank=mem:install_write_tap(0x2ffff0,0x2ffff1,'matrix_bank',function(_,data,mask)
    if mode==0 then return end
    local p=mem:read_u32(0x10eb0c)
    bank_writes=bank_writes+1
    event('bank',('edge=%d from=%02x to=%02x oldbank=%d newbank=%d stage=%02x mask=%04x sr=%04x pc=%06x classifier=%08x'):format(wins,route[wins] or 0,route[wins+1] or 0,mem:read_u8(0x105f02),data&7,mem:read_u8(0x10b005),mask,cpu.state.SR.value,cpu.state.CURPC.value,p))
  end)
  end
  if h.aes then install_bank() else h.at(1000,install_bank) end
  -- Next-IRQ sample like raster_detail.lua, plus write latency and VRAM resume.
  -- Data gathered for exactly the first 180 active frames of each combat.
  local sprite=h.m.devices[':spritegen']
  local vram=emu.item(sprite.items['0/m_videoram'])
  local offset=emu.item(sprite.items['0/m_vram_offset'])
  local resume=nil
  local function bucket()
    if metrics and active<live and fights>wins and mem:read_u8(0x10c120)==0 and mem:read_u8(0x10c1da)==0 then return metrics end
  end
  local function resume_access(kind)
    local s=irq_sample
    if not resume and (not s or s.main_kind) then return end
    local level=(cpu.state.SR.value>>8)&7
    local pc=cpu.state.CURPC.value
    if level~=0 and (level~=7 or pc>=0x100000) then return end
    -- Capture the first mainline VRAM access even when no known floor writer
    -- ran. This is diagnostic only: a first address write is a clue, not
    -- permission to expand the interrupt classifier without matched proof.
    if s and not s.main_kind then
      s.main_kind=kind;s.main_pc=pc;s.main_address=offset:read(0)
    end
    if not resume then return end
    if kind~='address' and offset:read(0)~=resume.address then resume.m.badresume=resume.m.badresume+1 end
    resume.m.resumes=resume.m.resumes+1;resume=nil
  end
  taps.ack=mem:install_write_tap(0x3c000c,0x3c000d,'matrix_irq',function(_,data,mask)
    if data&mask&2==0 or cpu.state.CURPC.value~=0x10ea80 then return end
    local m=bucket(); if not m then irq_sample=nil;return end
    local f=h.frame(); local line=(mem:read_u16(0x3c0006)>>7)-0xf8
    local function floor(expected)
      local delta=math.abs((vram:read(0x8432)>>7)-(expected>>7));delta=math.min(delta,512-delta)
      m.samples=m.samples+1;m.maxpx=math.max(m.maxpx,delta)
      if delta>8 then
        m.badframes[f]=true
        local s=irq_sample
        event('floor_alert',('fight=%d stage=%02x scanline=%d expected=%d actual=%d delta=%d interrupted_pc=%06x writer_pc=%06x ackcycles=%d usp=%06x interrupted_sr=%04x sample_line=%d pair_step=%d irq_floor_writes=%d last_irq_writer=%06x first_main_kind=%s first_main_pc=%06x first_main_address=%04x'):format(fights,mem:read_u8(0x10b005),line,expected>>7,vram:read(0x8432)>>7,delta,s.pc or 0,s.writer_pc or 0,s.cycles or 0,s.usp or 0,s.sr,s.line,s.step,s.irq_floor_writes or 0,s.last_irq_writer or 0,s.main_kind or 'none',s.main_pc or 0,s.main_address or 0))
      end
    end
    if irq_sample and irq_sample.m==m and irq_sample.expected and irq_sample.frame==f and line==irq_sample.line+irq_sample.step then
      floor(irq_sample.expected);if irq_sample.second then floor(irq_sample.second) end
      m.measured[f]=true
    end
    irq_sample=nil
    if line<24 or line>=239 then return end
    local usp=cpu.state.USP.value;local paired=mem:read_u16(0x108532)==0x0301
    local good=usp>=0x108600 and usp+(paired and 2 or 0)<0x1086a0 and usp&1==0
    m.acks=m.acks+1
    if cpu.state.A6.value~=0x108000 then m.bada6=m.bada6+1 end
    local sp=cpu.state.SP.value
    irq_sample={m=m,frame=f,line=line,step=paired and 2 or 1,expected=good and mem:read_u16(usp) or nil,second=good and paired and mem:read_u16(usp+2) or nil,time=h.m.time:as_double(),address=offset:read(0),sr=mem:read_u16(sp),pc=mem:read_u32(sp+2),usp=usp}
  end)
  taps.address=mem:install_write_tap(0x3c0000,0x3c0001,'matrix_vram_address',function() resume_access('address') end)
  taps.data=mem:install_write_tap(0x3c0002,0x3c0003,'matrix_vram_data',function()
    resume_access('data')
    local s=irq_sample;if not s or offset:read(0)~=0x8432 or (cpu.state.SR.value>>8)&7~=2 then return end
    local pc=cpu.state.CURPC.value
    -- Count every observed level-2 write to the floor address separately
    -- from the recognized writer whitelist; never relax the raster gate.
    s.irq_floor_writes=(s.irq_floor_writes or 0)+1;s.last_irq_writer=pc
    if s.written then return end
    if not (pc>=0x10ea80 and pc<0x10eb40 or pc>=0x2f8800 and pc<0x2fa000 or s.step==2 and pc==0x2f2c0) then return end
    s.written=true;s.m.writes=s.m.writes+1;s.writer_pc=pc;s.cycles=math.floor((h.m.time:as_double()-s.time)*12000000+0.5)
    if not s.expected then s.m.outside=s.m.outside+1 end
    if s.cycles>s.m.maxcycles then s.m.maxcycles=s.cycles;event('latency_peak',('fight=%d stage=%02x cycles=%d interrupted_pc=%06x writer_pc=%06x line=%d'):format(fights,mem:read_u8(0x10b005),s.cycles,s.pc,pc,s.line)) end
    if not resume and s.sr&0x0700==0 then resume=s end
  end)
  taps.read=mem:install_read_tap(0x3c0000,0x3c0003,'matrix_vram_read',function() resume_access('read') end)
  local function report()
    local m=metrics;local measured,bad=0,0
    for _ in pairs(m.measured) do measured=measured+1 end
    for _ in pairs(m.badframes) do bad=bad+1 end
    event('qualified',('index=%d from=%02x to=%02x bank=%d speed=%02x active=%d acks=%d samples=%d measured=%d writes=%d maxpx=%d badframes=%d outside=%d bada6=%d resumes=%d badresume=%d maxcycles=%d'):format(fights,route[fights-1] or 0,route[fights],banks[route[fights]],speedflag,active,m.acks,m.samples,measured,m.writes,m.maxpx,bad,m.outside,m.bada6,m.resumes,m.badresume,m.maxcycles))
    flags[#flags+1]=true
    metrics=nil;irq_sample=nil;resume=nil
  end
  emu.register_frame_done(function()
    if finished then return end
    local f=h.frame()
    if f%60==0 then exc.sample() end
    if exception then finish('native_exception');return end
    if reset then finish('reset');return end
    if f>=40000 then finish('deadline');return end
    if cur>0 and not confirmed and f>=cur+40 and f>=move then
      local id=mem:read_u8(0x10b070)
      if id==target then confirmed=true;h.p1(f+10,'A',8)
      else local p=path(id);if not p or #p==0 then finish('roster');return end;h.p1(f+1,p[1],3);move=f+14 end
    end
    if mode==0 then return end
    local stage,bank,state,lock,result,players=mem:read_u8(0x10b005),mem:read_u8(0x105f02),mem:read_u8(0x10b004),mem:read_u8(0x10c120),mem:read_u8(0x10c1da),mem:read_u8(0x10b408)
    -- Arm only when awaiting a new match. Clear after confirmed native entry.
    if fights==wins and route[wins+1] then
      mem:write_u8(0x105f7e,0xa5);mem:write_u8(0x105f7f,route[wins+1])
    end
    if f<1900 then return end
    local combat=state==2 and bank>=2 and bank<=6 and mem:read_u8(0x105f00)==1
    if combat and lock==0 and prevlock~=0 and wins==fights then pending=f end
    prevlock=lock
    if pending and f>=pending+20 then
      if not combat or lock~=0 or players~=1 or result~=0 then finish('unstable_entry');return end
      fights=fights+1;active=0;forced=false;pending=nil
      mem:write_u8(0x105f7e,0)
      event('fight',('index=%d stage=%02x wanted=%02x bank=%d fighter=%d opponent=%d speed=%02x'):format(fights,stage,route[fights],bank,mem:read_u8(0x106004),mem:read_u8(0x106104),mem:read_u8(0x105f80)))
      if stage~=route[fights] or bank~=banks[stage] or mem:read_u8(0x106004)~=target or mem:read_u8(0x105f80)~=speedflag then finish('wrong_route_or_speed');return end
      metrics={acks=0,samples=0,writes=0,maxpx=0,maxcycles=0,badframes={},measured={},outside=0,bada6=0,resumes=0,badresume=0}
      irq_sample=nil;resume=nil
    end
    if fights>wins and combat and lock==0 and result==0 then
      if stage~=route[fights] or bank~=banks[stage] or mem:read_u8(0x105f80)~=speedflag then finish('combat_state_changed');return end
      active=active+1
      local x1,x2=mem:read_u16(0x100002),mem:read_u16(0x100102)
      joy['P1 Left']:set_value(x1>x2+0x1000 and 1 or 0);joy['P1 Right']:set_value(x1+0x1000<x2 and 1 or 0)
      joy['P1 A']:set_value(f%11<4 and 1 or 0);joy['P1 B']:set_value(f%17<4 and 1 or 0);joy['P1 C']:set_value(f%19<5 and 1 or 0);joy['P1 D']:set_value(f%37<4 and 1 or 0)
      if active>=live and not forced then
        report();if fights==#route then finish(nil);return end
        mem:write_u8(0x10610c,0xff);forced=true
      end
    else release() end
    if fights>wins and result==3 then
      local loser=mem:read_u8(0x10c130)
      if loser~=2 or not forced then finish('unexpected_winner');return end
      wins=wins+1;event('win',('index=%d stage=%02x bank=%d loser=%d'):format(wins,stage,bank,loser))
    end
    if fights>0 and players==0 and bank==0 then finish('unexpected_title');return end
  end)
end

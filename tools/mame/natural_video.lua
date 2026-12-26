-- Read-only raster and native game-update observer for natural full-life rounds.
-- Uses the same floor IRQ/paired-row/resume contract as the directed transition
-- probe, but observes the complete active round, not only its first 180 frames.
return function(h)
  local mem,cpu=h.mem,h.cpu
  local sprite=h.m.devices[':spritegen']
  local vram=emu.item(sprite.items['0/m_videoram'])
  local offset=emu.item(sprite.items['0/m_vram_offset'])
  local current,sample,resume=nil,nil,nil
  local taps={}; h.natural_video_taps=taps
  local function event(tag,details)
    print(('NATURAL_VIDEO event=%s frame=%d %s'):format(tag,h.frame(),details))
  end
  local function active()
    return current and mem:read_u8(0x10b004)==2 and mem:read_u8(0x10c120)==0 and mem:read_u8(0x10c1da)==0
      and mem:read_u8(0x10b005)==current.stage and mem:read_u8(0x105f02)==current.bank
  end
  local function bucket() if active() and current.dm then return current end end
  local function count(t) local n=0;for _ in pairs(t) do n=n+1 end;return n end
  local function cycles() return h.m.time:as_double()*12000000 end
  local function measure(s,expected,line)
    local m=s.m
    local actual=vram:read(0x8432)>>7
    local want=expected>>7
    local delta=math.abs(actual-want);delta=math.min(delta,512-delta)
    m.samples=m.samples+1;m.measured[s.frame]=true;m.maxpx=math.max(m.maxpx,delta)
    if delta>8 then
      m.badframes[s.frame]=true
      -- Keep the first bad scanline per frame and the worst measured offset.
      if not m.alerted[s.frame] then
        m.alerted[s.frame]=true
        event('floor_alert',('round=%d stage=%02x scanline=%d expected=%d actual=%d delta=%d interrupted_pc=%06x writer_pc=%06x ackcycles=%d usp=%06x'):format(m.id,m.stage,line,want,actual,delta,s.pc,s.writer or 0,s.latency or 0,s.usp))
      end
    end
  end
  local function access(kind)
    if not resume then return end
    local level=(cpu.state.SR.value>>8)&7
    if level~=0 and (level~=7 or cpu.state.CURPC.value>=0x100000) then return end
    local m=resume.m;m.resumes=m.resumes+1
    if kind~='address' and offset:read(0)~=resume.address then m.badresume=m.badresume+1 end
    resume=nil
  end
  taps.irq=mem:install_write_tap(0x3c000c,0x3c000d,'natural_video_irq',function(_,data,mask)
    if current and data&mask&4~=0 and cpu.state.CURPC.value==0x9250 then current.vblanks=current.vblanks+1 end
    if data&mask&2==0 or cpu.state.CURPC.value~=0x10ea80 then return end
    local m=bucket()
    local f=h.frame();local line=(mem:read_u16(0x3c0006)>>7)-0xf8
    if sample and sample.expected then
      if m==sample.m and f==sample.frame and line==sample.line+sample.step then
        measure(sample,sample.expected,sample.line)
        if sample.second then measure(sample,sample.second,sample.line+1) end
      else sample.m.unmeasured=sample.m.unmeasured+1 end
    end
    sample=nil
    if not m or line<24 or line>=239 then return end
    local usp=cpu.state.USP.value;local paired=mem:read_u16(0x108532)==0x0301
    local valid=usp>=0x108600 and usp+(paired and 2 or 0)<0x1086a0 and usp&1==0
    m.acks=m.acks+1
    if cpu.state.A6.value~=0x108000 then m.bada6=m.bada6+1 end
    local sp=cpu.state.SP.value
    sample={m=m,frame=f,line=line,step=paired and 2 or 1,expected=valid and mem:read_u16(usp) or nil,
      second=valid and paired and mem:read_u16(usp+2) or nil,cycle=cycles(),address=offset:read(0),sr=mem:read_u16(sp),pc=mem:read_u32(sp+2),usp=usp}
  end)
  taps.address=mem:install_write_tap(0x3c0000,0x3c0001,'natural_video_addr',function() access('address') end)
  taps.data=mem:install_write_tap(0x3c0002,0x3c0003,'natural_video_data',function()
    access('data')
    local s=sample;if not s or s.writer or offset:read(0)~=0x8432 or (cpu.state.SR.value>>8)&7~=2 then return end
    local pc=cpu.state.CURPC.value
    if not (pc>=0x10ea80 and pc<0x10eb40 or pc>=0x2f8800 and pc<0x2fa000 or s.step==2 and pc==0x2f2c0) then return end
    s.writer=pc;s.latency=math.floor(cycles()-s.cycle+0.5);local m=s.m
    m.writes=m.writes+1;m.maxcycles=math.max(m.maxcycles,s.latency)
    if not s.expected then m.outside=m.outside+1 end
    if not resume and s.sr&0x0700==0 then resume=s end
  end)
  taps.read=mem:install_read_tap(0x3c0000,0x3c0003,'natural_video_read',function() access('read') end)
  taps.update=mem:install_write_tap(0x300000,0x300001,'natural_video_update',function(_,_,mask)
    if current and mask&0xff~=0 and cpu.state.CURPC.value==0xe7b2 then current.updates=current.updates+1 end
  end)
  local function install_bank()
    taps.bank=mem:install_write_tap(0x2ffff0,0x2ffff1,'natural_video_bank',function(_,data,mask)
      -- Capture only the native protected transition instruction. Other bank
      -- accesses have their own hardware-bus qualification suite.
      if cpu.state.CURPC.value==0x04d5fa then
        event('bank',('stage=%02x oldbank=%d newbank=%d mask=%04x sr=%04x classifier=%08x'):format(mem:read_u8(0x10b005),mem:read_u8(0x105f02),data&7,mask,cpu.state.SR.value,mem:read_u32(0x10eb0c)))
      end
    end)
  end
  if h.aes then install_bank() else h.at(1000,install_bank) end
  local function begin(id,stage,bank,dm)
    assert(not current,'overlapping natural video rounds')
    current={id=id,stage=stage,bank=bank,dm=dm,active=0,acks=0,samples=0,writes=0,maxpx=0,maxcycles=0,
      measured={},badframes={},alerted={},unmeasured=0,outside=0,bada6=0,resumes=0,badresume=0,
      updates=0,vblanks=0,intervals=0,zero=0,one=0,multiple=0,zero_run=0,max_zero_run=0,update_total=0,vblank_total=0}
    sample=nil;resume=nil
  end
  local function tick()
    local m=assert(current);local f=h.frame();m.active=m.active+1
    if m.last_active and f==m.last_active+1 then
      m.intervals=m.intervals+1;m.update_total=m.update_total+m.updates;m.vblank_total=m.vblank_total+m.vblanks
      if m.updates==0 then m.zero=m.zero+1;m.zero_run=m.zero_run+1;m.max_zero_run=math.max(m.max_zero_run,m.zero_run)
      elseif m.updates==1 then m.one=m.one+1;m.zero_run=0
      else m.multiple=m.multiple+1;m.zero_run=0 end
    else m.zero_run=0 end
    m.last_active=f;m.updates=0;m.vblanks=0
  end
  local function finish(active_frames)
    local m=assert(current);assert(m.active==active_frames)
    if sample and sample.expected then m.unmeasured=m.unmeasured+1 end
    event('round',('round=%d stage=%02x bank=%d active=%d acks=%d samples=%d measured=%d writes=%d maxpx=%d badframes=%d outside=%d bada6=%d resumes=%d badresume=%d maxcycles=%d unmeasured=%d pending_resume=%d intervals=%d zero=%d one=%d multiple=%d max_zero_run=%d update_total=%d vblank_total=%d'):format(m.id,m.stage,m.bank,m.active,m.acks,m.samples,count(m.measured),m.writes,m.maxpx,count(m.badframes),m.outside,m.bada6,m.resumes,m.badresume,m.maxcycles,m.unmeasured,resume and 1 or 0,m.intervals,m.zero,m.one,m.multiple,m.max_zero_run,m.update_total,m.vblank_total))
    current=nil;sample=nil;resume=nil
  end
  return {begin=begin,tick=tick,finish=finish}
end

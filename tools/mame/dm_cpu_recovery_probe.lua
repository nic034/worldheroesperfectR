-- Directed fall/countdown fixture, native recovery and result routines.
-- Only stage and KO life are forced; for deterministic CPU probability
-- coverage, temporarily set ladder progress to 15 during each countdown.
-- Restore progress immediately after a recovery or before match result.
return function(h)
  local m=h.mem; local stage=tonumber(os.getenv('S') or '1c',16)
  local expected=os.getenv('WHPR_RECOVERY_EXPECT') or 'recover'
  local victim=tonumber(os.getenv('WHPR_RECOVERY_VICTIM') or '2')
  local mash=os.getenv('WHPR_RECOVERY_MASH')=='1'
  local life=0x10600c+(victim-1)*256
  local falls=life+0x1a
  local cnt,ctim,progress=0x105f06,0x105f0a,0x10e216
  local active,attempts,recovered,previous,armed,count5,terminal=0,0,0,0,false,false,false
  local saved=nil; local last_count=-1; local started=false
  local awaiting_result=false; local result_seen=false; local terminal_at=0; local gate=false
  local mash_scheduled=false
  local function value(a) return m:read_u8(a) end
  local function restore() if saved then m:write_u8(progress,saved);saved=nil end end
  local function finish(ok,reason)
    if terminal then return end
    terminal=true;restore()
    print(('RECOVERY_RESULT %s reason=%s victim=%d attempts=%d recovered=%d falls=%d frames=%d'):format(ok and 'PASS' or 'FAIL',reason,victim,attempts,recovered,value(falls),h.frame()))
    h.m:exit()
  end
  if not h.aes then h.coin(480);h.coin(580) end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,'A',8) end
  for f=400,2400,50 do h.at(f,function() m:write_u8(0x105f7e,0xa5);m:write_u8(0x105f7f,stage) end) end
  h.p1(1520,'Right',8);h.p1(1570,'A',8)
  emu.register_frame_done(function()
    if terminal then return end
    local f=h.frame();local c=value(cnt);local digit=value(ctim)
    local fight=value(0x10b005)==stage and value(0x105f02)>=2 and value(0x10b004)==2 and value(0x10c120)==0 and value(0x10b408)==1
    if fight then started=true end
    if awaiting_result then
      if value(0x10c1da)>=3 then result_seen=true end
      if result_seen and f-terminal_at>60 and value(0x10b004)==2 and value(0x10c120)==0 and value(0x10c1da)==0 and value(0x105f02)>=2 then
        print(('RECOVERY_NEXT frame=%d stage=%02x bank=%d'):format(f,value(0x10b005),value(0x105f02)))
        finish(gate,'third_fall_and_next_match');return
      end
      if f-terminal_at>4500 then finish(false,'missing_next_match');return end
      return
    end
    if started and f>=10000 then finish(false,'deadline');return end
    if f>=10000 and not started then finish(false,'no_match');return end
    if fight and not armed and attempts<3 then
      active=active+1
      if active>=90 then
        attempts=attempts+1;armed=true;active=0;count5=false
        m:write_u8(life,0xff)
        print(('RECOVERY_INJECT frame=%d attempt=%d victim=%d falls_prior=%d'):format(f,attempts,victim,value(falls)))
      end
    end
    if armed and c==0xfe then
      if not saved and victim==2 then saved=value(progress);m:write_u8(progress,15) end
      if victim==1 and mash and not mash_scheduled then
        mash_scheduled=true
        for k=0,180 do
          h.p1(f+1+k*2,k%2==0 and 'A' or 'B',1)
        end
      end
      if digit~=last_count then print(('RECOVERY_COUNT frame=%d attempt=%d digit=%d falls=%d life=%02x'):format(f,attempts,digit,value(falls),value(life)));last_count=digit end
      if digit>=5 and digit<=9 then count5=true end
    end
    if armed and previous==0xfe and c==0 and value(life)~=0xff and fight then
      restore();recovered=recovered+1;armed=false;last_count=-1
      print(('RECOVERY_UP frame=%d attempt=%d life=%02x other=%02x falls=%d count5=%s'):format(f,attempts,value(life),value(victim==2 and 0x10600c or 0x10610c),value(falls),tostring(count5)))
      if victim==1 then finish(mash and attempts==1 and value(falls)==1 and value(life)==0x3c,'human_input_control');return end
      if attempts==3 or not count5 or value(falls)~=attempts or value(life)~=(attempts==1 and 0x3c or 0x1e) then finish(false,'invalid_recovery');return end
    end
    if armed and (c==0xfd or value(0x10c1da)>=3) then
      restore();print(('RECOVERY_TERMINAL frame=%d attempt=%d cnt=%02x fall=%d life=%02x'):format(f,attempts,c,value(falls),value(life)))
      if victim==2 then
        gate=expected=='recover' and attempts==3 and recovered==2 and value(falls)==3 or expected~='recover' and attempts==1 and recovered==0 and count5
        awaiting_result=true;terminal_at=f;result_seen=value(0x10c1da)>=3
      else finish(not mash and attempts==1 and recovered==0 and count5,'no_recovery_control') end
      return
    end
    previous=c
  end)
end

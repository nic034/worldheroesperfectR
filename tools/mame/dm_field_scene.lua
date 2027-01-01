-- Two-player field diagnostics. Force selection only via frame_probe and drive
-- both controllers. Record hardware sprite position as well as the RAM scroll.
return function(h)
  local base=debug.getinfo(1,'S').source:sub(2):match('^(.*[/\\])')
  local dest=assert(os.getenv('OUT'))
  local m=h.mem;local sg=h.m.devices[':spritegen']
  local v=emu.item(sg.items['0/m_videoram'])
  local target=assert(tonumber(os.getenv('STAGE'),16))
  local out=assert(io.open(dest..'/scene.csv','w'))
  local shot=tonumber(os.getenv('WHPR_FIELD_SHOT') or '30')
  local trace=assert(io.open(dest..'/sound.csv','w'))
  local geometry=target==0x1c and assert(io.open(dest..'/mesh-columns.csv','w')) or nil
  if geometry then geometry:write('t,frame,column,scb2,scb3,scb4,first_tile\n') end
  local tick=0
  local probes={};h.field_scene=probes
  if target==0x1a then dofile(base..'satellite_audio.lua')(h,dest) end
  local function state(a) return (m:read_u16(a+0x60da)-m:read_u16(a+0x64))&0xffff end
  trace:write('t,frame,pc,cue,p1,p2,att1,att2,caller\n')
  probes.queue=m:install_write_tap(0x10b04c,0x10b04d,'field_sound',function(_,d,mask)
    if tick>0 and h.cpu.state.CURPC.value==0x9c66 then
      local function get(n) return h.cpu.state[n].value end
      trace:write(('%d,%d,%x,%02x,%x,%x,%x,%x,%x\n'):format(tick,h.frame(),get('CURPC'),get('D0')&255,state(0x100000),state(0x100100),m:read_u16(0x106050),m:read_u16(0x106150),m:read_u32(get('SP'))))
    end
  end)
  out:write('t,frame,stage,camX,camY,layer,SCB1_X,SCB1_Y,SCB50_X,SCB50_Y,SCB1_zoom,p1state,p2state,p1x,p1y,p2x,p2y,scrollcycle,p1char,p2char,control,bank,speed\n')
  probes.stop=emu.add_machine_stop_notifier(function() out:close();trace:close();if geometry then geometry:close() end end)
  if os.getenv('WHPR_FIELD_RASTER')=='1' then
    dofile(base..'raster_detail.lua')(h,{stage=target,active=function() return tick>0 end})
  end
  local start=0
  dofile(base..'frame_probe.lua')(h,function(t,set,j1,j2,right)
    if start==0 then start=t end
    tick=t
    local function pos(a) return v:read(a)>>7 end
    local function w(a) return m:read_u16(a) end
    local function b(a) return m:read_u8(a) end
    local stage=b(0x10b005)
    out:write(('%d,%d,%02x,%d,%d,%d,%d,%d,%d,%d,%d,%x,%x,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n'):format(t,h.frame(),stage,w(0x10b010),w(0x10b012),w(0x108236),pos(0x8401),(-pos(0x8201))%512,pos(0x8432),(-pos(0x8232))%512,v:read(0x8001),state(0x100000),state(0x100100),w(0x100002),w(0x100000),w(0x100102),w(0x100100),w(0x108234),b(0x106004),b(0x106104),b(0x10c120),b(0x105f02),b(0x105f80)))
    if geometry then
      for n=1,21 do
        geometry:write(('%d,%d,%d,%04x,%04x,%04x,%04x\n'):format(t,h.frame(),n,v:read(0x8000+n),v:read(0x8200+n),v:read(0x8400+n),v:read(n*64)))
      end
    end
    if shot>0 and (t%shot==0 or (t>=431 and t<451)) then h.m.screens[':screen']:snapshot(dest..('/shot_%04d.png'):format(t)) end
    local f=t-start
    if target==0x1c then
      if f>=420 and f<800 then set(j1,1,'Up',f%90<6) end
    elseif target==0x1a then
      local phase=f%240
      set(j1,1,'Left',phase<120);set(j2,2,'Right',phase<120)
      set(j1,1,'Right',phase>=120);set(j2,2,'Left',phase>=120)
    elseif target==0x18 and os.getenv('WHPR_FIELD_DASH')=='1' then
      local a=f%110
      local direction=(a<55)==right and 'Right' or 'Left'
      set(j1,1,direction,a%55<2 or a%55>=4 and a%55<19)
    else
      local a=f%200
      set(j1,1,'Up',a%65<6)
      set(j1,1,'Left',a<95);set(j1,1,'Right',a>=105)
      set(j2,2,'Left',a<95);set(j2,2,'Right',a>=105)
    end
  end)
end

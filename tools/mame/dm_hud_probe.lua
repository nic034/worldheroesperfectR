-- Read-only FIX observer for reported Japanese status text / DM life-bar
-- collisions. A baseline must trigger the collision for a positive A/B result.
-- Delegates input/raster measurement to the existing scenario.
return function(h)
 local m=h.mem
 local stage=assert(tonumber(assert(os.getenv('S')),16))
 local sg=h.m.devices[':spritegen']
 local offset=emu.item(sg.items['0/m_vram_offset'])
 local vram=emu.item(sg.items['0/m_videoram'])
 local top,bottom,overlap,frames,complete=0,0,0,0,0
 local native_pc={}
 local function active()
  local bank=m:read_u8(0x105f02)
  return m:read_u8(0x10b005)==stage and bank>=2 and bank<=7
      and m:read_u8(0x10b004)==2 and m:read_u8(0x10c120)==0
 end
 local function base() return (m:read_u8(0x10b40f)==0) and 0x70a5 or 0x70a3 end
 local function row(a,b)
  local delta=a-b
  return delta>=0 and delta<=29*0x20 and delta%0x20==0
 end
 _G.whpr_dm_hud_tap=m:install_write_tap(0x3c0002,0x3c0003,'dm-hud',function(_,data,mask)
  if mask~=0xffff or not active() then return end
  local a=offset:read(0);local b=base()
  if row(a,b) then
   if (data&0xff00)==0xe400 then top=top+1 end
   if (data&0xff00)==0x0a00 then
    overlap=overlap+1
    local pc=h.cpu.state.CURPC.value
    native_pc[pc]=(native_pc[pc] or 0)+1
   end
  elseif row(a,b+1) and (data&0xff00)==0xea00 then bottom=bottom+1 end
 end)
 emu.register_frame_done(function()
  if not active() then return end
  frames=frames+1
  local b=base(); local count=0
  for x=0,29 do
   if (vram:read(b+x*0x20)&0xff00)==0xe400 and (vram:read(b+1+x*0x20)&0xff00)==0xea00 then count=count+1 end
  end
  if count==30 then complete=complete+1 end
 end)
 emu.register_stop(function()
  print(string.format('DM_HUD stage=%02x frames=%d top=%d bottom=%d overlap=%d complete=%d',stage,frames,top,bottom,overlap,complete))
  for pc,n in pairs(native_pc) do print(string.format('DM_HUD_PC pc=%06x writes=%d',pc,n)) end
 end)
 dofile(assert(os.getenv('WHPR_HUD_SCENARIO')))(h)
end

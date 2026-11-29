-- Sample MAME's actual generated active sprite lists during visible raster IRQs.
-- MAME neogeo_spr.cpp parse_sprites alternates 0x8600/0x8680 by scanline parity.
-- Sampling at IRQ is not continuous; slot 0 is ambiguous with zero padding.
local inner=dofile(assert(os.getenv('WHPR_FINE_SCRIPT')))
return function(h)
 local m=h.mem;local cpu=h.cpu;local sg=h.m.devices[':spritegen'];local v=emu.item(sg.items['0/m_videoram']);local off=emu.item(sg.items['0/m_vram_offset']);local out=assert(io.open(assert(os.getenv('OUT'))..'/beam.tsv','w'))
 local samples,peak,full,invalid,mainx,irqx,mainy=0,0,0,0,0,0,0;local last=-1;local lines={};local hits={};local taps={};_G.whpr_beam_taps=taps
 out:write('frame\tline\tpc\taddr\told\tnew\tmask\n')
 local function active() return h.frame()>2200 and m:read_u8(0x10b004)==2 and m:read_u8(0x10c120)==0 and m:read_u8(0x105f02)>=2 and m:read_u8(0x105f02)<=7 end
 local function line() return (m:read_u16(0x3c0006)>>7)-0xf8 end
 taps[1]=m:install_write_tap(0x3c000c,0x3c000d,'active_list',function(_,data,mask)
  if (data&mask&2)==0 or not active() then return end
  local y=line();if y<16 or y>=240 then return end
  local id=h.frame()*264+y;if id==last then return end;last=id
  local base=(y&1)==0 and 0x8600 or 0x8680;local n=0;local prev=-1;local gap=false
  for i=0,95 do local sl=v:read(base+i)
   if sl~=0 then n=n+1;if sl>=384 or sl<=prev or gap then invalid=invalid+1 end;prev=sl
   elseif i>0 then gap=true end
  end
  samples=samples+1;peak=math.max(peak,n);if n>=95 then full=full+1;lines[y]=(lines[y] or 0)+1 end
 end)
 taps[2]=m:install_write_tap(0x3c0002,0x3c0003,'floor_mid',function(_,data,mask)
  if not active() then return end;local a=off:read(0);if a~=0x8432 and a~=0x8232 then return end
  local y=line();if y<16 or y>=240 then return end
  local old=v:read(a);local new=(old&(~mask&65535))|(data&mask);if old==new then return end
  local sr=cpu.state.SR.value;local pc=cpu.state.CURPC.value
  if ((sr>>8)&7)==0 then if a==0x8432 then mainx=mainx+1 else mainy=mainy+1 end;hits[pc]=(hits[pc] or 0)+1
   if mainx+mainy<=500 then out:write(string.format('%d\t%d\t%06x\t%04x\t%04x\t%04x\t%04x\n',h.frame(),y,pc,a,old,new,sr)) end
  elseif a==0x8432 then irqx=irqx+1 end
 end)
 emu.register_stop(function() out:close();print(string.format('BEAM samples=%d peak_nonzero=%d near_full=%d invalid=%d mainx=%d mainy=%d irqx=%d',samples,peak,full,invalid,mainx,mainy,irqx));for pc,n in pairs(hits) do print(string.format('BEAM_PC %06x %d',pc,n)) end end)
 inner(h)
end

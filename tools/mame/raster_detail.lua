-- Attribute missed/incorrect floor raster writes to the actual interrupted PC.
-- Acknowledge at RAM IRQ entry, capture the exception frame before pushes.
-- Last interval is excluded; skipped lines are not inferred from PC ranges.
local inner=dofile(assert(os.getenv('WHPR_FINE_SCRIPT')))
return function(h)
 local m=h.mem;local cpu=h.cpu;local sg=h.m.devices[':spritegen'];local v=emu.item(sg.items['0/m_videoram']);local off=emu.item(sg.items['0/m_vram_offset']);local dir=assert(os.getenv('OUT'));local out=assert(io.open(dir..'/raster.tsv','w'))
 local errors=assert(io.open(dir..'/floor_errors.tsv','w'))
 local taps={};_G.whpr_raster_taps=taps;local p=nil;local hist={};local samples,skip,bad,maxerr,a6bad=0,0,0,0,0;local frames={}
 out:write('pc\tsr\tsamples\tskipped\tbad_gt2\tmax_px\n')
 errors:write('frame\tline\tpc\tsr\tactual_x\texpected_x\terror_px\twritten\n')
 local function active() return h.frame()>2200 and m:read_u8(0x10b004)==2 and m:read_u8(0x10c120)==0 and m:read_u8(0x105f02)>=2 and m:read_u8(0x105f02)<=7 end
 local function finish()
  if not p then return end
  local x=v:read(0x8432)>>7;local want=p.want>>7;local d=math.abs(x-want);d=math.min(d,512-d);local key=string.format('%06x\t%04x',p.pc,p.sr);local s=hist[key] or {0,0,0,0};hist[key]=s;s[1]=s[1]+1;samples=samples+1
  if not p.written then skip=skip+1;s[2]=s[2]+1 end
  if d>2 then
   bad=bad+1;s[3]=s[3]+1
   errors:write(string.format('%d\t%d\t%06x\t%04x\t%d\t%d\t%d\t%d\n',p.frame,p.line,p.pc,p.sr,x,want,d,p.written and 1 or 0))
  end
  if d>8 then frames[p.frame]=true end;maxerr=math.max(maxerr,d);s[4]=math.max(s[4],d);p=nil
 end
 taps[1]=m:install_write_tap(0x3c000c,0x3c000d,'detail_ack',function(_,data,mask)
  if (data&mask&2)==0 or cpu.state.CURPC.value~=0x10ea80 then return end
  local l=(m:read_u16(0x3c0006)>>7)-0xf8
  if p and p.frame==h.frame() and l==p.line+1 then finish() else p=nil end
  if not active() or l<24 or l>=239 then return end
  local sp=cpu.state.SP.value;local usp=cpu.state.USP.value
  if usp<0x100000 or usp>0x10fffe then return end
  local sr=m:read_u16(sp);local pc=m:read_u32(sp+2);if cpu.state.A6.value~=0x108000 then a6bad=a6bad+1 end
  p={line=l,frame=h.frame(),sr=sr,pc=pc,want=m:read_u16(usp),written=false}
 end)
 taps[2]=m:install_write_tap(0x3c0002,0x3c0003,'detail_data',function(_,data,mask)
  if not p or off:read(0)~=0x8432 then return end
  local pc=cpu.state.CURPC.value
  if (pc>=0x10ea80 and pc<0x10eb40) or (pc>=0x2f8800 and pc<0x2fa000) then p.written=true end
 end)
 emu.register_stop(function() local n=0;for _ in pairs(frames) do n=n+1 end;for k,s in pairs(hist) do out:write(k,'\t',table.concat(s,'\t'),'\n') end;out:close();errors:close();print(string.format('RASTER samples=%d skipped=%d error_gt2=%d max_px=%d bad_frames_gt8=%d a6_ne_108000=%d',samples,skip,bad,maxerr,n,a6bad)) end)
 inner(h)
end

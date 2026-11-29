-- Observe actual attacking objects at accepted-hit writes.
-- Parent fine_visual.lua supplies reproducible 1P input and no forced hits.
local inner=dofile(assert(os.getenv('WHPR_FINE_SCRIPT')))
return function(h)
  local m=h.mem;local cpu=h.cpu;local out=assert(io.open(assert(os.getenv('OUT'))..'/contacts.tsv','w'))
  local hits=0;local far=0;local projectile=0;local unknown=0
  out:write('frame\tpc\tattack\tsource\tsrc_handler\tsrc_x\tsrc_y\ttarget\ttarget_x\ttarget_y\tplayer_sep\tobject_sep\tbox_ptr\tbox_first\n')
  local function dist(a,b) local d=math.abs(a-b);return math.min(d,65536-d)/256 end
  local taps={};_G.whpr_contact_taps=taps
  for p=0,1 do local dst=0x106050+p*256
    taps[#taps+1]=m:install_write_tap(dst,dst+1,'contact'..p,function(_,data,mask)
      if mask~=0xffff or data==0 then return end
      local a5=cpu.state.A5.value;local a0=cpu.state.A0.value;local code=data&0xffff
      if a5<0x100000 or a5>0x10fffc or a0<0x100000 or a0>0x10fffc then unknown=unknown+1;return end
      local sx,sy=m:read_u16(a5+2),m:read_u16(a5);local tx,ty=m:read_u16(a0+2),m:read_u16(a0)
      local sep=dist(m:read_u16(0x100002),m:read_u16(0x100102));local os=dist(sx,tx)
      local ptr=m:read_u32(m:read_u32(0x200074)+4*code);local raw='invalid'
      if ptr>=0x200 and ptr<0x2ffff8 and ptr%2==0 then raw=string.format('%04x/%04x/%04x/%04x',m:read_u16(ptr),m:read_u16(ptr+2),m:read_u16(ptr+4),m:read_u16(ptr+6)) end
      hits=hits+1;if sep>100 then far=far+1 end;if a5~=0x100000 and a5~=0x100100 then projectile=projectile+1 end
      out:write(string.format('%d\t%06x\t%04x\t%06x\t%06x\t%04x\t%04x\t%06x\t%04x\t%04x\t%.2f\t%.2f\t%06x\t%s\n',h.frame(),cpu.state.CURPC.value,code,a5,m:read_u32(a5+4),sx,sy,a0,tx,ty,sep,os,ptr,raw));out:flush()
    end)
  end
  emu.register_stop(function() print(string.format('CONTACT accepted=%d far=%d nonplayer=%d invalid=%d',hits,far,projectile,unknown));out:close() end)
  inner(h)
end

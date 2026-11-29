return function(h)
 local m=h.mem;local cpu=h.cpu;local seen=false;local prev=''; local f=0
 local a={0x3063,0x3414,0x3065,0x30c0,0x30c1,0x30c2,0x3006,0x30be}
 local function bytes(addr,n)local r={};for i=0,n-1 do r[#r+1]=string.format('%02x',m:read_u8(addr+i))end;return table.concat(r,' ')end
 local function state() local r={};for _,o in ipairs(a)do r[#r+1]=string.format('%04x=%02x',o,m:read_u8(0x108000+o))end;return table.concat(r,' ')end
 local inj=os.getenv('INJECT')=='1';local fired=false
 _G.diptap2=m:install_write_tap(0x10b062,0x10b063,'dips',function(_,d,mask)
 if cpu.state.CURPC.value==0x10bf6 and not fired then fired=true;print('SOFT_DIP',bytes(0x10fd84,16),'MVS',m:read_u8(0x10fd82));if inj then m:write_u8(0x10fd88,assert(tonumber(os.getenv('VALUE') or '255')));print('INJECTED',bytes(0x10fd84,16)) end end end)
 emu.register_frame_done(function() f=h.frame();local s=state();if s~=prev and f<1100 then print('STATE',f,s);prev=s end;if f==1100 then print('END',f,fired,bytes(0x10fd84,16));h.m:exit()end end)
end

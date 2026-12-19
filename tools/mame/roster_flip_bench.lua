-- Only the original diagnostic cartridge; no game or copied character assets.
local m=manager.machine
local cpu=assert(m.devices[':maincpu'])
local mem=assert(cpu.spaces['program'])
local screen=assert(m.screens[':screen'])
local dir=assert(os.getenv('WHPR_FLIP_DIR'))
local rows={}
local f=assert(io.open(dir..'/tiles.txt','r'))
for line in f:lines() do
  local a,b,c,d=line:match('^(%d+) (%d+) (%d+) (%d+)$')
  assert(a)
  rows[#rows+1]={tonumber(a),tonumber(b),tonumber(c),tonumber(d)}
end
f:close()
assert(#rows==4)
local frame=0
local exact, compact, exact2, compact2
local w,h
local function vram(a,v)
  mem:write_u16(0x3c0000,a)
  mem:write_u16(0x3c0002,v)
end
local function set(mode)
  for i,t in ipairs(rows) do
    local low,attr=t[1],t[2]
    if mode~='exact' then
      low,attr=t[3],t[4]
      if mode=='bad' then attr=attr&0xfffc end
    end
    vram(i*64,low)
    vram(i*64+1,attr)
  end
end
local function get()
  local s,x,y=screen:pixels()
  assert(#s==4*x*y)
  if w then assert(w==x and h==y) else w,h=x,y end
  return s
end
local function differences(a,b)
  assert(#a==#b)
  local n=0
  for i=1,#a,4 do if a:sub(i,i+3)~=b:sub(i,i+3) then n=n+1 end end
  return n
end
local function diversity(a)
  local seen={}
  local background=a:sub(1,4)
  local pixels=0
  for i=1,#a,4 do local p=a:sub(i,i+3); seen[p]=true; if p~=background then pixels=pixels+1 end end
  local count=0; for _ in pairs(seen) do count=count+1 end
  return count,pixels
end
emu.register_frame_done(function()
  frame=frame+1
  if frame==490 and m.system.name=='neogeo' then mem:write_u8(0x380021,0) end
  if frame==500 then
    assert(mem:read_u32(0x180)==0x464c4950 and mem:read_u32(0x184)==0x2d444941
      and mem:read_u32(0x188)==0x472d3230 and mem:read_u32(0x18c)==0x32362121,'wrong fixture')
    cpu.state['SR'].value=0x2700
    cpu.state['SP'].value=0x10fff0
    cpu.state['PC'].value=0x200
    mem:write_u8(0x3a0013,0)
    mem:write_u8(0x3a001b,0)
    mem:write_u16(0x3c0006,0)
    mem:write_u16(0x3c000c,7)
    mem:write_u16(0x3c0004,1)
    for a=0x8200,0x837c do vram(a,0) end
    for a=0x7000,0x7fff do vram(a,0) end
    mem:write_u16(0x401ffe,0)
    for i=0,15 do mem:write_u16(0x400020+i*2,(i<<8)|((15-i)<<4)|i) end
    for i=1,4 do
      vram(0x8000+i,0x0fff)
      vram(0x8200+i,((512-64)<<7)|1)
      vram(0x8400+i,(i*48)<<7)
    end
    set('exact')
  elseif frame==505 then exact=get()
  elseif frame==506 then exact2=get();set('compact')
  elseif frame==511 then compact=get()
  elseif frame==512 then compact2=get();set('bad')
  elseif frame==517 then
    local bad=get()
    local colors,pixels=diversity(exact)
    print(string.format('FLIP_RESULT {"width":%d,"height":%d,"exact_vs_compact_different_pixels":%d,"negative_different_pixels":%d,"unique_colors":%d,"non_background_pixels":%d,"stable_exact":%s,"stable_compact":%s}',
       w,h,differences(exact,compact),differences(exact,bad),colors,pixels,tostring(exact==exact2),tostring(compact==compact2)))
    m:exit()
  end
end)

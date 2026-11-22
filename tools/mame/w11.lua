return function(h)
  local work = os.getenv("WHPR_WORK_DIR") or "work"
  h.hold(700,":AUDIO_COIN","Coin 1",30)
  h.hold(780,":AUDIO_COIN","Coin 1",30)
  h.start1(860,10); h.start1(1000,10)
  for k=0,2 do h.p1(1050+k*30,"A",8) end
  local M=h.mem; local vaddr,vmod=0,1; local v={}; local done=false
  h.at(2,function()
    _G.vt=M:install_write_tap(0x3c0000,0x3c000f,"vram",function(off,data,mask)
      local r=off&0xe
      if r==0 then vaddr=data elseif r==4 then vmod=data
      elseif r==2 then v[vaddr]=data; vaddr=(vaddr+vmod)&0xffff end
    end)
    _G.e=M:install_write_tap(0x10e204,0x10e205,"e",function(off,data,mask)
      if not done and h.cpu.state["CURPC"].value==0x4220a then done=true
        local f=assert(io.open(work .. "/wh2_ms_vram.txt","w"))
        local addresses={}
        for address in pairs(v) do addresses[#addresses+1]=address end
        table.sort(addresses)
        for _,address in ipairs(addresses) do
          f:write(string.format("%04x %04x\n",address,v[address]))
        end
        f:close()
        print("VSNAP",h.frame())
      end
    end)
  end)
  h.exit(1200)
end

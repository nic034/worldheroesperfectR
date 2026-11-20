-- variante de couche tirée au hasard (WH2 0x10FF6) : OFF décale toutes les entrées, affiche $244 de la couche (0x10824C)
return function(h)
  local S=tonumber(os.getenv("S"),16); local O=tonumber(os.getenv("OFF") or "0"); local tag=os.getenv("TAG")
  for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,S) end) end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+O+k*40,"A",8) end
  h.p1(1900+O,"Right",8); h.p1(1950+O,"A",8)
  h.at(2700+O,function() print(string.format("OFF %d stage %02x variante %04x",O,h.mem:read_u8(0x10b005),h.mem:read_u16(0x10824c))) end)
  h.snap(2700+O,"/home/claude/snap/var_"..tag..".png")
  h.exit(2702+O)
end

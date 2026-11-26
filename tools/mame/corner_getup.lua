-- Pose au coin puis relevé avant la fin du compte : J1 mis au tapis (vie 0xFF), secoue le stick + A ; l'ordinateur (J2) saute au coin.
-- Sortie : états, positions et vies des deux joueurs toutes les 10 images.
return function(h)
  for f=400,2400,50 do h.at(f,function() h.mem:write_u8(0x105f7e,0xa5); h.mem:write_u8(0x105f7f,0x1c) end) end
  for k=0,8 do h.start1(500+k*60,8) end
  for k=0,6 do h.p1(1100+k*40,"A",8) end
  h.p1(1900,"Right",8); h.p1(1950,"A",8)
  h.at(2700,function() h.mem:write_u8(0x10600c,0xff) end)        -- J1 au tapis
  for f=3000,3700,4 do h.p1(f,((f//4)%2==0) and "Left" or "Right",2); h.p1(f+2,"A",2) end   -- secouer + bouton
  for f=2700,4400,10 do h.at(f,function() local m=h.mem; local s=""
    for _,b in ipairs({0x100000,0x100100}) do s=s..string.format(" | st=%04x ph=%02x x=%04x vie=%02x",(m:read_u16(b+0x60da)-m:read_u16(b+0x64))&0xffff,m:read_u8(b+0x60dc),m:read_u16(b+2),m:read_u8(b+0x600c)) end
    print(string.format("U f%d cnt=%02x c46=%02x 4120=%02x%s",f,m:read_u8(0x105f06),m:read_u8(0x105f07),m:read_u8(0x10c120),s)) end) end
  h.exit(4400)
end

-- send sound commands at fixed frames; env CMDS="e2,e3,..." START frame
return function(h)
  local cmds={}
  for c in string.gmatch(os.getenv("CMDS"),"[^,]+") do cmds[#cmds+1]=tonumber(c,16) end
  local st=tonumber(os.getenv("START"))
  for i,c in ipairs(cmds) do
    h.at(st+(i-1)*150,function() h.mem:write_u8(0x320000,c) print(string.format("f%d CMD %02x",h.frame(),c)) end)
  end
  h.exit(st+#cmds*150+10)
end

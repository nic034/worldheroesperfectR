local base=dofile(os.getenv("WHPR_SCEN"))
return function(h)
  h.at(2700,function() local f=io.open("/tmp/bank.bin","wb"); for a=0x200000,0x2fffff do f:write(string.char(h.mem:read_u8(a))) end; f:close() end)
  base(h)
end

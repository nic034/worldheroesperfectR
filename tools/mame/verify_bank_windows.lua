-- Compare the fixed 68000 window and every available selector to a verified NEO.
local file = assert(io.open(assert(os.getenv("WHPR_BANK_NEO")), "rb"))
local header = assert(file:read(4096))
local size = string.unpack("<I4", header, 5)
local bank_size = 0x100000
assert(header:sub(1, 4) == "NEO\1" and (size == 8 * bank_size or size == 9 * bank_size))
local program = assert(file:read(size))
file:close()
assert(#program == size)
local mem = manager.machine.devices[":maincpu"].spaces["program"]

local function compare(label, base, expected, first)
  for offset = first, bank_size - 1, 2 do
    local actual = mem:read_u16(base + offset)
    local value = string.unpack("<I2", program, expected + offset + 1)
    if actual ~= value then
      error(string.format("%s +%06x: expected %04x, got %04x", label, offset, value, actual))
    end
  end
  print(string.format("BANK %s %d bytes OK", label, bank_size - first))
end

local frames, ran = 0, false
emu.register_frame_done(function()
  frames = frames + 1
  if frames < 500 or ran then return end -- let the BIOS install the MVS cart's bank handler
  ran = true
  local ok, err = pcall(function()
    compare("fixed", 0x000000, 0, 0x80) -- BIOS overlay for the first 128 bytes
    for selector = 0, (size // bank_size) - 2 do
      mem:write_u16(0x2ffff0, selector)
      compare(string.format("selector %d", selector), 0x200000, (selector + 1) * bank_size, 0)
    end
  end)
  mem:write_u16(0x2ffff0, 0)
  if not ok then print(err) end
  print("WHPR_RESULT bank_windows " .. (ok and "PASS" or "FAIL"))
  manager.machine:exit()
end)

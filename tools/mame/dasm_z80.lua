-- Désassemble le Z80 (audiocpu) d'un jeu chargé dans MAME : DASM_OUT, DASM_START, DASM_LEN (hexadécimal) dans l'environnement.
-- Usage : mame <système> <jeu> -debug -debugger none -autoboot_script dasm_z80.lua -seconds_to_run 3
local out = os.getenv("DASM_OUT") or "/tmp/z80.txt"
local start = os.getenv("DASM_START") or "0"
local len = os.getenv("DASM_LEN") or "8000"
local done = false
emu.register_frame_done(function()
  if done then return end
  done = true
  manager.machine.debugger:command(string.format("dasm %s,0x%s,0x%s,1,audiocpu", out, start, len))
  manager.machine:exit()
end)

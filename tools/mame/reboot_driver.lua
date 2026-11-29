-- MAME invokes autoboot_script again after soft_reset. Keep one scheduler.
if not _G.whpr_reboot_driver_started then
 _G.whpr_reboot_driver_started=true
 dofile(assert(os.getenv('WHPR_DRIVE')))
end

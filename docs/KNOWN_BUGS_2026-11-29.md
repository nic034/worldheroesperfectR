# Stock gameplay bug audit — MVS round-time hardening (2026-11-29)

The original WHP code at 0x10C00 reads BIOS_GAME_DIP+4 (0x10FD88) as an unsigned binary round duration, divides by ten, converts to packed BCD and adds one via ABCD. The latter is intentional: the initial counter is one greater than the visible duration, with 99 wrapping to 00. No range check existed before conversion. Injecting 100 or 255 into the BIOS-provided work-RAM value demonstrated wrong initial timer values 01 and 96.

The new guarded JSR at 0x10C00 calls an 18-byte routine in the unreachable tail of the title's fixed-ROM trampoline at 0x4D7DE. The builder checks the exact original bytes and trampoline size. Values 0–99 are unchanged; larger values fall back to 99. No changes to the physical backup RAM, BIOS work-RAM settings or normal timer algorithm. This does not reproduce physical cartridge contact failure or prove that the reported 30-second round and missing hitboxes have the same cause. A separate exploratory injection of 255 into 0x10FD93 also propagated to 0x10B006; language bounds and other settings still require independent validation.

## Measured results

MAME 0.276, old corner-fix ROM and freshly compiled candidate. The driver injects only the selected BIOS soft-DIP value at the startup write at PC 0x10BF6, and observes game RAM at frame 1100. Each row is two sessions (old/new).

| Platform | Input decimal | Old RAM 0x10B414 (hex) | New RAM 0x10B414 (hex) |
|---|---:|---|---|
| MVS Europe | 255 | 96 | 00 |
| MVS Europe | 100 | 01 | 00 |
| MVS Europe | 70 | 71 | 71 |
| MVS Europe | 30 | 31 | 31 |
| MVS Europe | 0 | 01 | 01 |
| MVS Europe | BIOS default 99 | 00 | 00 |
| AES Japan | BIOS default 99 | 00 | 00 |

All 14 sessions completed. Three existing tests (normal, deathmatch, normal_match) passed. Full MAME software audit passed. Only 090-p1.p1 changed among 24 components. Build ZIP: 19,653,324 bytes, SHA-256 8af9336d35d617e6d21ac162317206b4d0fe3ac6a0c7429c2f0572c7c4768260. IPS pack regenerated and independently applied with the GUI patcher's CLI path: all 24 decompressed files identical to the new compiled ROM. Pack SHA-256 d5be29739feb6cb3cbfca1939ab79ad18cd7fa945dfe01092e527defd14941f6.

To replay the diagnostic, use DRIVE_SCRIPT=tools/mame/soft_dip_probe.lua, INJECT=1, VALUE=255 and the existing drive.lua autoboot driver on MVS with the official euro BIOS. INJECT=0 observes the actual BIOS defaults. The probe deliberately injects a fault in emulated work RAM; it does not emulate a bad physical contact. The full regression suite, hardware testing and complete MVS backup-RAM audit remain open.

## Remaining stock bug audit

Gokuu's normal throw fix remains integrated. The taunt freeze, wake-up throw loop, boss collision boxes and exact autoguard timings remain unqualified. Historical fighting-game references distinguish autoguard and projectile-breaking properties of specific moves from bugs; preserve them until a precise exploit is reproduced. General last-moment projectile reflection is a separate feature request until a cartridge-code defect is established. A MiSTer report of an intro sprite issue does not establish that the stock C-ROM tables are corrupt. The Neo Geo CD crash is outside the cartridge target. No blanket invincibility, recovery or hitbox modification was applied.

References:
- https://wiki.neogeodev.org/index.php/BIOS_RAM_locations
- https://wiki.neogeodev.org/index.php/Backup_RAM
- https://archive.supercombo.gg/t/world-heroes-perfect-join-srksnk-on-efnet-frame-data-for-almost-half-the-cast/35149
- https://github.com/MiSTer-devel/NeoGeo_MiSTer/issues/65

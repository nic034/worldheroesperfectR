# MAME arena background and raster assertions

ROM from published WHPR_IPS.zip on main (720e295). MAME 0.276, AES with UniBIOS 4.0, MVS with the Europe BIOS.

The background replay measures frames in the intended active fight. The raster probe checks floor X against the game table at consecutive raster IRQs. The older base-to-raster timing count is retained for diagnosis. A floor assertion fails on a measured displacement above 8 px, a raster write sourced outside the floor table, or a failed raster probe. The probe also reports mismatched VRAM address restoration independently.

| Arena | System | Active frames | Samples | Max floor error | Frames > 8 px | Outside-table writes | D / E | VRAM resume errors |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 0x15 | AES | 1021 | 34929 | 15 px | 12 | 9 | 20 / 0 | 0 |
| 0x15 | MVS | 1021 | 31710 | 37 px | 17 | 22 | 43 / 0 | 0 |
| 0x16 | AES | 1021 | 32637 | 12 px | 3 | 14 | 12 / 0 | 0 |
| 0x16 | MVS | 1021 | 32338 | 32 px | 42 | 30 | 28 / 0 | 0 |
| 0x17 | AES | 1021 | 33899 | 12 px | 1 | 3 | 0 / 0 | 0 |
| 0x17 | MVS | 1021 | 33596 | 16 px | 32 | 0 | 0 / 0 | 0 |
| 0x18 | AES | 1021 | 34515 | 13 px | 7 | 7 | 0 / 0 | 0 |
| 0x18 | MVS | 1021 | 31396 | 15 px | 60 | 17 | 0 / 0 | 0 |
| 0x19 | AES | 1021 | 37604 | 12 px | 2 | 61 | 0 / 62 | 0 |
| 0x19 | MVS | 1021 | 33282 | 17 px | 60 | 24 | 0 / 28 | 0 |
| 0x1a | AES | 1021 | 34858 | 17 px | 2 | 0 | 0 / 0 | 0 |
| 0x1a | MVS | 1021 | 31639 | 13 px | 36 | 27 | 0 / 0 | 0 |
| 0x1b | AES | 1021 | 34960 | 10 px | 1 | 4 | 0 / 0 | 0 |
| 0x1b | MVS | 1021 | 32557 | 13 px | 38 | 1 | 0 / 0 | 0 |
| 0x1c | AES | 1021 | 34192 | 0 px | 0 | 0 | 0 / 0 | 0 |
| 0x1c | MVS | 1021 | 34026 | 0 px | 0 | 12 | 0 / 0 | 0 |

The background assertions pass in 10/16 runs. The direct floor assertion passes in 1/16 runs. D and E count writes moving a visible foreground or hazard sprite chain head during the scanline window. The separate active sprite list and physical output were outside this replay.

From the repository root, run python3 tools/mame/test_modes.py --background with the patcher output as --hashpath and with both the output and the BIOS folder on --rompath, separated by a semicolon. Add --system neogeo --bios euro for MVS.

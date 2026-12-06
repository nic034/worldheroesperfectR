# World Heroes Perfect R

A Neo Geo AES and MVS mod for World Heroes Perfect. WHP R adds eight World Heroes 2 Death Match arenas, an animated title, and 19 selectable fighters including Zeus, NEO-DIO and Son Gokuu. It also includes targeted infinite-combo fixes, a throw fix for Son Gokuu and one cursor sound per change in MODE SELECT.

## Install

Download [WHPR_IPS.zip](patches/WHPR_IPS.zip) and use it with your original `WHP.zip`. The [installation guide](patches/README.md) covers the Python patcher, expected archive contents and troubleshooting.

The patcher verifies all 24 output ROM components and writes the following files to `OUT`.

| Output | Use |
|---|---|
| `whpdm.zip` and `neogeo.xml` | MAME ROM set and matching software list |
| `WHPR.neo` | NEO cartridge image |

### MAME

Keep the generated `whpdm.zip` and `neogeo.xml` together in `OUT` and supply your own BIOS archives in `bios`. The current software list explicitly declares the standard cartridge with `slot=rom`, which fixes intermittent MVS resets at the title screen in MAME 0.276. The updated patcher also adds the declaration when generating a set from an older supported kit. [Cold-boot diagnosis and results](docs/STARTUP_LOGO_VALIDATION.md#mvs-cold-boot)

```sh
mame -hashpath OUT -rompath 'OUT;bios' -verifysoftware neogeo
mame aes -bios unibios40 -cart whpdm -hashpath OUT -rompath 'OUT;bios'
mame neogeo -bios euro whpdm -hashpath OUT -rompath 'OUT;bios'
```

### NeoSD / Geolith / MiSTer

For NeoSD, keep the patcher's **Include NeoSD C32 export (sprite tile compatibility)** option checked, then flash `WHPR_NeoSD_C32.neo` from the cartridge menu. The current kit enables this option by default in the GUI. For Geolith and MiSTer, use `WHPR.neo`. A single-module MiSTer setup requires 128 MiB SDRAM for this layout. See the [startup logo qualification bench](docs/STARTUP_LOGO_VALIDATION.md) for physical MiSTer verification.

#### NeoSD Pro sprite corruption

The leading hypothesis is that NeoSD Pro ignores bit 18 of the sprite tile index when reading the C-ROMs. Reads at or above 32 MiB then wrap into the first 32 MiB and fetch the wrong tiles. This explains the mosaic corruption on the MODE SELECT screen and in Death Match backgrounds. The C32 patch moves the affected tiles below 32 MiB. The corruption was reproduced in MAME by simulating this address alias. The cause still needs to be confirmed on a physical cartridge.

### Darksoft and BackBit

Enable the matching patcher option for Darksoft MultiAES/MultiMVS or BackBit Platinum MVS. Both exports contain the same 8 MiB program as the MAME set and `WHPR.neo`. See the [installation paths](patches/README.md) and [format and banking tests](docs/PATCHER_VALIDATION.md#cross-format-verification).

## ROM architecture

The compact program payload contains 2 MiB of P1 followed by 6 MiB of P2 in chip byte order. MAME uses `load16_word_swap` for both. Writes to `0x2FFFF0` select the bank mapped at `0x200000–0x2FFFFF`.

| Program data | Offset in the program payload | 68000 window | Selector |
|---|---:|---|---:|
| P1, fixed program | `0x000000` | `0x000000–0x0FFFFF` | Always mapped |
| P1, switchable half | `0x100000` | `0x200000–0x2FFFFF` | 0 |
| P2, title and mode selector | `0x200000` | `0x200000–0x2FFFFF` | 1 |
| P2, Death Match code and arenas | `0x300000–0x7FFFFF` | `0x200000–0x2FFFFF` | 2–6 |

The fixed-ROM stage loader reuses the active Death Match bank to choose the next arena. It masks interrupts while updating the cartridge selector and its RAM state. See the [stage banking tests](docs/PATCHER_VALIDATION.md#death-match-stage-banking).

For the rest of the memory map, see the [architecture notes](docs/ARCHITECTURE.md) and [MAME software list](patches/neogeo.xml).

## Build from source

Use Linux or WSL with `binutils-m68k-linux-gnu`, `z80asm`, Python 3, Capstone, Pillow and MAME. Supply your own WHP, WH2 and Neo Geo BIOS archives. Set `WHPR_TITLE_PNG` to the approved title image if it is outside `assets/approved_title.png`. To reproduce the Saturn thumbnail, set `WHPR_ZEUS_PORTRAIT_PNG` to the matching 22 × 30 indexed image in Zeus palette `0x34`.

```sh
python3 tools/build/prepare_inputs.py /path/wh2.zip /path/whp.zip /path/neogeo.zip work
bash tools/build/prepare_captures.sh work
bash tools/build/rebuild.sh work build-stage
python3 tools/build/mkips.py xml build-stage/whpdm.zip build-stage/neogeo.xml
python3 tools/build/export_rom.py build-stage/whpdm.zip build-stage/neogeo.xml normalized
```

## Validation

Run the [published release audit](docs/PATCHER_VALIDATION.md#current-main-release-audit) on the checked-out commit. The ROM-free checks run on Windows and Linux CI. The full MAME 0.276 bench verified all seven switchable program windows, the animated title, and the menu routes into NORMAL and Death Match on AES with UniBIOS 4.0 and MVS with the Europe BIOS. [Runtime bench](docs/STARTUP_LOGO_VALIDATION.md#repeatable-automated-bench)

A successful file/export audit is not a hardware or visual qualification. The current compact release has known residual raster and sprite-list limitations.

Floor lettering can shift during Death Match on Exploding Spike and Skinhead. The measurements below cover both AES and MVS.

- [Mode selector input and Z80 audio tests](docs/MODE_SELECT_INPUT.md)
- [Death Match graphics and floor raster measurements](docs/CROM_DEATHMATCH_BENCH.md#décalage-du-texte-au-sol-des-rings)
- [IPS kit verification](docs/PATCHER_VALIDATION.md)
- [Gameplay reports and open work](docs/SUITE.md)
- [Hardware compatibility and silent-failure bench](docs/HARDWARE_BENCH.md):
  44 AES/MVS sensor controls, native 68000 exceptions including startup,
  actual ROM-window samples, fixed input identity and Continue return scenarios.
  The runner validates its sensors before the game; physical work uses the
  [field procedure](docs/HARDWARE_FIELD_TEST.md).

# World Heroes Perfect R

A Neo Geo AES and MVS mod for World Heroes Perfect, featuring eight World Heroes 2 Death Match arenas, an animated title and 19 selectable fighters, including Zeus, NEO-DIO and Son Gokuu. It also includes targeted infinite-combo fixes, a throw fix for Son Gokuu and one cursor sound per change in MODE SELECT.

> [!IMPORTANT]
> **Minimum verified NeoSD firmware for WHP R gameplay — `1.06 R10 40`.**
>
> In the **December 8, 2026** hardware test, this firmware resolved all previously observed in-game graphics glitches.
>
> The current IPS kit includes the VRAM timing fix that restored the title screen on NeoSD. It also restores the full flare on the right of the R, verified across 256 frames in MAME 0.276.
>
> The tested update file was `BF0DA6_update.upd`. Download the firmware for your registered NeoSD from [Terraonion's download area](https://downloads.terraonion.com/).

## Install

1. Download [WHPR_IPS.zip](patches/WHPR_IPS.zip) and prepare your original WHP ZIP. The patcher detects version A (legacy dump) or version B (MAME dump).
2. Follow the [installation guide](patches/README.md) to run the Python patcher.
3. After **PASS**, open `OUT` next to the patcher and use the output for your platform.

The kit fixes returning to character selection after a Death Match loss and Continue. It restores the normal program bank and disables the Death Match raster before the selection opens. [Validation](docs/PATCHER_VALIDATION.md#death-match-continue)

| Platform | Output |
|---|---|
| MAME AES / MVS | `whpdm.zip` and `neogeo.xml` |
| NeoSD / NeoSD Pro | `WHPR_NeoSD_C32.neo` — GUI export enabled by default |
| Geolith / MiSTer | `WHPR.neo` |
| Darksoft MultiAES / MultiMVS | `WHPR_Darksoft.zip` — enable the matching export |
| BackBit Platinum MVS | `WHPR_BackBit.zip` — enable the matching export |

### MAME

Keep the generated `whpdm.zip` and `neogeo.xml` together in `OUT` and supply your own BIOS archives in `bios`.

```sh
mame -hashpath OUT -rompath 'OUT;bios' -verifysoftware neogeo
mame aes -bios unibios40 -cart whpdm -hashpath OUT -rompath 'OUT;bios'
mame neogeo -bios euro whpdm -hashpath OUT -rompath 'OUT;bios'
```

### NeoSD

Build a fresh `WHPR_NeoSD_C32.neo` with the current IPS kit. The GUI selects **Include NeoSD C32 export (sprite tile compatibility)** by default. Flash the generated `.neo` from the cartridge menu. [Release checksums and test coverage](docs/PATCHER_VALIDATION.md#death-match-continue)

### Geolith / MiSTer

For Geolith and MiSTer, use `WHPR.neo`. A single-module MiSTer setup requires **128 MiB SDRAM** for this layout.

### Darksoft and BackBit

Enable the matching patcher export and follow the [platform installation instructions](patches/README.md). Extract the generated package to the location required by your cartridge.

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

- [ROM architecture and memory map](docs/ARCHITECTURE.md)
- [Patcher, export and release validation](docs/PATCHER_VALIDATION.md)
- [Startup, title and menu tests](docs/STARTUP_LOGO_VALIDATION.md)
- [Hardware compatibility bench](docs/HARDWARE_BENCH.md) and [field procedure](docs/HARDWARE_FIELD_TEST.md)
- [Gameplay reports and open work](docs/SUITE.md)

Historical MAME measurements recorded raster and sprite-list limitations, including floor-lettering shifts on Exploding Spike and Skinhead. See the [Death Match graphics bench](docs/CROM_DEATHMATCH_BENCH.md#décalage-du-texte-au-sol-des-rings) for the measured results.

# World Heroes Perfect R

A modification of **World Heroes Perfect** (ADK, 1995) for Neo Geo AES and MVS, bringing the Deathmatch mode of World Heroes 2 to WHP, with a redesigned animated title, 19 selectable fighters and targeted gameplay fixes.

## Features

| Area | Implemented |
|---|---|
| Title | Full replacement logo, animated R highlight, dedicated palette and sprite cleanup |
| Mode selection | NORMAL GAME / DEATH MATCH, one or two players, disagreement roulette, timeout and late join |
| Roster | 19 selectable fighters, including Zeus, NEO-DIO and Son Gokuu, without secret codes |
| Portraits | Native Gokuu and NEO-DIO portraits; Zeus thumbnail derived from the original sprite; extended cursor navigation |
| Deathmatch arenas | Eight WH2 arenas, backgrounds, palettes, hazards and raster floor perspective |
| Boss stages | Native PRNG chooses one of the eight arenas when any of the three unlocked fighters participates |
| Deathmatch rules | Single life bar, referee countdown, falls, recovery, 200-count timer, results and bonus |
| Sound | WH2 mode-select voice and effects, SSG effects, 136 additional samples and four Deathmatch music tracks |
| CPU opponent | Bounded movement and corner movement based on the WHP AI |
| Gokuu throw | Unblockable final impact of the normal throw (attack 0x094D) |
| Warm reset | Restore bank zero and clear Deathmatch/raster state |
| Countdown | Corrected position of the digit 1 |
| Match completion | Assign return corners according to actual fighter positions to avoid a collision deadlock after Time Over |
| Experimental raster | Optional safe-return classification; disabled by default |

The original NORMAL mode remains the reference. Boss balance, all endings and full hardware compatibility are not yet qualified.

## Validation status

Testing uses MAME 0.276, official Japanese and Asian AES BIOSes, official European MVS BIOS and UniBIOS 4.0. These results are from different revisions; they must not be treated as one complete qualification of the current binary.

| Campaign | Result |
|---|---|
| Historical 38-scenario regression | 38/38, before full title and roster expansion |
| Full title | 550 observed title frames per AES/MVS platform; no observed sprite leakage |
| Start from title | 4/4 AES/MVS × NORMAL/DEATHMATCH |
| Warm reset | 4/4 from title or Deathmatch, on the earlier full-title build |
| Roster | 12/12 fighter/platform/mode starts, 240 active frames each |
| Random arenas | 12/12 starts, 5,760 active frames, five distinct arenas observed |
| End-of-match corner fix | Nine successful result scenarios, with accelerated timer/life |
| Boss progression | Two accelerated campaigns of 12 consecutive victories, Gokuu AES and Zeus MVS, through NEO-DIO |
| Latest ROM audit | 24 components, MAME audit passed |

See [the current boss qualification](docs/BOSS_ENDINGS_2026-11-29.md), [title and reset tests](docs/FULL_TITLE_AES_MVS_2026-11-29.md), [roster and random arenas](docs/ROSTER_RANDOM_2026-11-29.md) and [merge report](docs/MERGE_BRANCHES_2026-11-29.md).

## Build from source

Linux or WSL is recommended. Install Python 3.9+, GNU m68k binutils, z80asm, Capstone, Pillow and MAME:

```sh
sudo apt install binutils-m68k-linux-gnu z80asm python3 python3-pip mame
python3 -m pip install capstone Pillow
```

Use your own original WHP, WH2 and Neo Geo BIOS archives. Prepare a new work directory and supply the approved 1448 × 1086 title artwork at `assets/approved_title.png`, or set `WHPR_TITLE_PNG` to its absolute path. The artwork is supplied separately; it is not yet committed.

```sh
python3 tools/build/prepare_inputs.py /path/wh2.zip /path/whp.zip /path/neogeo.zip work
bash tools/build/prepare_captures.sh work
bash tools/build/rebuild.sh --check work
bash tools/build/rebuild.sh work build
python3 tools/build/mkips.py xml build/whpdm.zip build/neogeo.xml
```

The capture stage prepares WH2 mode-select RAM, palette and VRAM data, the selector background, arena tiles, title graphics and music traces. Set `WHPR_HASHPATH` if MAME cannot find the original software lists. Keep `whpdm-raster.json` beside the matching ZIP; its hash binds the raster symbol map to that exact build.

### Run

Place the appropriate BIOS set in the ROM path. Use a separate software-list directory rather than overwriting MAME's original list.

```sh
mame aes -bios japan -cart whpdm -hashpath build -rompath 'build;work'
mame neogeo -bios euro whpdm -hashpath build -rompath 'build;work'
mame -hashpath build -rompath 'build;work' -verifysoftware neogeo
```

### Regression tests

```sh
bash tools/build/qualify.sh work qualification-new
python3 tools/mame/test_modes.py --all --rompath 'build;work'
python3 tools/mame/test_modes.py --stages --rompath 'build;work'
python3 tools/mame/test_modes.py --traps --rompath 'build;work'
python3 tools/mame/test_modes.py --background --rompath 'build;work'
```

The qualification launcher requires a new output directory and produces logs, a status file and checksums. The 38-scenario suite does not cover every visual defect or every boss ending. The additional Lua drivers include `test_title.lua`, `test_start.lua`, `test_reboot.lua`, `random_stage.lua`, `fine_visual.lua` and `solo_visual.lua`. Use the exact BIOS and ROM revision described in each report.

### IPS patches

The existing binary patch directory predates the current build and must not be used for this revision. Generate a new local pack using the original WHP archive (not the normalized work archive unless the manifest matches):

```sh
python3 tools/build/mkips.py creer /path/whp.zip build/whpdm.zip ips-new
python3 tools/build/mkips.py appliquer /path/whp.zip ips-new rebuilt/whpdm.zip
```

Create the output parent directory first. The patch manifest checks every reconstructed component's size, CRC32 and SHA-1. New files are patched from an empty file. Patches may contain original game data, so use them with your own ROMs. The new GUI patcher and refreshed pack are described separately when published.

## Technical overview

- P1 hooks plus seven 1 MiB P2 banks; bank selection at 0x2FFFF0. Bank 1 hosts the relocated WH2 mode selector and full-title routine; banks 2–7 host Deathmatch.
- The mode selector saves and restores the relevant WHP RAM context. Mode and player choices are stored at 0x105F00 and 0x105F01.
- WH2 graphics are addressed above 0x2000000. The full title uses a 256 × 128 logo within 20 overlay sprite columns and a dedicated palette; `dm-c9/c10` also contain the Zeus thumbnail.
- Extended M1 and V4 provide the WH2 audio data.
- The optional `WHPR_RASTER_SAFE_RETURNS=1` build changes the VRAM busy table. It is disabled by default because previous measurements showed a larger peak ring-floor error. Regenerate the XML for any experimental build.

See [architecture notes](docs/ARCHITECTURE.md) and [Deathmatch implementation history](docs/DEATHMATCH_COMBAT.md). Older reports describe earlier builds and retain their original measurements.

## Roadmap

See the [English development roadmap](docs/SUITE.md). Priorities are complete boss outcomes, ending demos, character-table bounds, victory text corruption, raster clipping/flicker, infinite combos and other gameplay exploits, and physical AES/MVS validation.

The repository contains development sources and tools; original dumps, BIOSes, artwork and compiled ROM ZIPs are local inputs or outputs. No claim is made that all historical files or source comments have already been translated.

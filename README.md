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
| Muscle Power weak Bomber | Four extra pre-cancel recovery frames; tested Lariat loop broken |
| NEO-DIO aerial HK | Existing longer landing state; tested seven-hit inter-hop chain broken, single-hop four hits preserved |
| Ryoko dash crouching MP | Provisional four-frame recovery adjustment; tested defense gap enlarged, exact infinite still unconfirmed |
| Hanzou grounded ABC | Four extra first-phase recovery frames on all four pose scripts; tested Dash HK dizzy loop broken |
| Captain Kidd hop | Five extra landing recovery frames; tested crouching HP and standing HK loops are broken |
| Jack dash LK | Four extra recovery frames on attack 0x072E; tested corner loop is guardable |
| Gokuu throw | Unblockable final impact of the normal throw (attack 0x094D) |
| Warm reset | Restore bank zero and clear Deathmatch/raster state |
| MVS timer hardening | Reject invalid BIOS round-duration values above 99 without modifying backup RAM |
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
| MVS round-duration validation | 14 comparison sessions, 3 regression scenarios and ROM audit passed |
| Jack anti-loop | AES/MVS NORMAL and DM targeted tests; first-hit damage preserved; 3 regression scenarios passed |
| Kidd anti-loop | Crouching HP and standing HK targeted AES/MVS NORMAL/DM tests; first-hit damage preserved; jump escape verified |
| Hanzou anti-loop | Targeted AES/MVS NORMAL/DM, four ABC directions; initial damage unchanged; 3/3 regression tests |
| Muscle / NEO-DIO / Ryoko | 65 complete frame-probe sessions; targeted results and limitations in [recovery report](docs/ANTI_LOOPS_RECOVERY_2026-11-29.md); 3/3 regression tests |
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

### IPS patcher (Windows / Linux)

The obsolete binary patch files have been removed from the current branch. Use the [English GUI patcher](patch%20ips/whpr_patcher.py) and the matching local `WHPR_IPS.zip` pack instead. Keep both files in the same folder, double-click the Python script, select the original WHP ZIP and a fresh output directory, then click **PATCH & VERIFY ROM**.

Python 3.9+ with Tkinter is sufficient; no third-party packages or compiler are needed to apply the patches. The GUI verifies all 24 output components against the manifest and MAME software list, refuses to overwrite existing files and leaves the original archive unchanged. It outputs `whpdm.zip` and `neogeo.xml`.

The current 19-patch bundle was rebuilt and successfully applied to the original archive supplied by the owner. All 24 components match the latest individual recovery-adjustment build byte for byte; CLI reconstruction and MAME audit passed (GUI button tested on the previous bundle). The bundle is supplied separately (not uploaded through the connector). Its SHA-256 is `e61a496946f733af87e4685f433173e786152aec658fc6214fd8f8f67863175d`.

To regenerate a pack from your own original WHP and the compiled build:

```sh
python3 tools/build/mkips.py creer /path/whp.zip build/whpdm.zip ips-new
python3 -m zipfile -c WHPR_IPS.zip ips-new/*.ips ips-new/manifeste.json ips-new/neogeo.xml ips-new/vide.bin
python3 "patch ips/whpr_patcher.py" --apply /path/whp.zip WHPR_IPS.zip rebuilt
```

Use the exact original archive variant matching the manifest CRCs. The normalized work ZIP is not necessarily interchangeable. Patches contain game data: keep them for personal use with your own ROMs. See the [patcher instructions](patch%20ips/README.md).

## Normalized ROM export (review candidate)

Generate a portable 24-component MAME set and TerraOnion NEO container after building the original sparse set. This is a lossless layout migration, not a gameplay patch.

```sh
python3 tools/build/normalize_whpr.py build/whpdm.zip build/neogeo.xml normalized
python3 tools/build/mk_normalized_ips.py build/whpdm.zip normalized/whpdm.zip normalized/neogeo.xml WHPR_IPS_normalization.zip
python3 "patch ips/whpr_patcher.py" --apply build/whpdm.zip WHPR_IPS_normalization.zip rebuilt
```

Keep the sparse build and its XML as inputs to the existing build tools. The normalized XML is generated for each build; do not substitute a different revision's hashes. C1–C16 are 4 MiB each, paired and interleaved across 64 MiB, preserving all existing tile addresses. P1 is reordered into linear chip order with MAME word swap; P2 stays 7 MiB, giving 9 MiB of total program data. Fixed ROM is 128 KiB; M and V are unchanged. The normalized output is intended for explicit qualification on Geolith, NeoSD and MiSTer, not certified on these targets.

The migration IPS ZIP is local-only and uses the exact preceding WHPDM ZIP as the source, not stock WHP. A stock-source pack can be generated using the same generator with a verified original WHP ZIP, but must be separately qualified. See [normalization validation](docs/NORMALIZATION_VALIDATION_2026-11-29.md) and [patcher notes](patch%20ips/README.md).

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

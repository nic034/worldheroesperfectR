# World Heroes Perfect R

A Neo Geo AES and MVS mod for World Heroes Perfect, featuring eight World Heroes 2 Death Match arenas, an animated title and 19 selectable fighters, including Zeus, NEO-DIO and Son Gokuu. It also includes targeted infinite-combo fixes, a throw fix for Son Gokuu and one cursor sound per change in MODE SELECT.

> [!IMPORTANT]
> **Minimum verified NeoSD Pro firmware for WHP R gameplay — `1.06 R10 40`.**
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

**December 28 palette update (Geolith):** guard the native WHP palette animation in active Death Match. This fixes overwritten background colours (factory safety stripes and Jungle truck wheels) and the associated palette flicker, while preserving native Normal-mode palette animation. 46/46 focused DM palette tests passed; the exact reported blue border and any remaining non-palette flicker still need field confirmation. [Evidence and limitations](docs/GEOLITH_DM_PALETTE_2026-12-28.md).

**December 28 update (Geolith):** fix a Z80 warm-reset sound lockup after the BIOS/card transition, disable the in-game memory-card save UI in MVS, and retain AES card saving. At PLAYER SELECT, press **Down** from Hanzou to select Zeus and **Up** from Zeus to return; the existing route from Fuuma is retained. The candidate passed 608 input-only directional transitions across both standard and C32 layouts, AES/MVS and both controllers. Standard Geolith also passed six Normal-mode audio/card transitions. [Field report and test limits](docs/GEOLITH_NAVIGATION_CARD_RELEASE_2026-12-28.md).

The kit fixes returning to character selection after a Death Match loss and Continue. It restores the normal program bank and disables the Death Match raster before the selection opens. The kit also waits for the fighters before displaying the Death Match clock and corrects Satellite Beam laser sound routing. [Validation](docs/PATCHER_VALIDATION.md#death-match-continue)

On the Death Match oil arena (`0x15`), the life bar now keeps Japanese status text from flashing across it, and Zeus's Japanese victory quote retains its intended glyph colours. The fix keeps the existing 8 MiB program layout and the NeoSD C32 sprite layout. The visual correction passed the AES and MVS MAME arena matrix; [the test report](docs/DEATHMATCH_VISUAL_FIX_2026-12-20.md) records the remaining strict bank-register alerts and the open physical NeoSD check.

After confirming the fighters, choose **Standard** (Up) or **Turbo** (Down) beneath the portrait grid and press **A**. In versus, Player 1 chooses the speed for both fighters. Standard is the default after ten seconds. Turbo increases walking and dash speed by 12.5% outside the water arena and keeps the original attack timing. Jump direction handling is restored to the native zero-delay decoder in both speeds. The fix removes direction-dependent freezes without altering jump physics. [Jump-direction validation](docs/PATCHER_VALIDATION.md#jump-direction-input-fix) [Speed selection and MAME results](docs/PATCHER_VALIDATION.md#standard-and-turbo-in-the-ips-kit)

Jungle retains its stage-specific HUD threshold and native SCB2 fill address restoration at `$BE1C/$BE1E`. The new kit also corrects the residual raster skips in Exploding Spike (`0x17`), stage `0x19` and Skinhead (`0x1B`), with separate program-bank handlers. The fixed P1, Jungle raster handler and unrelated banks remain byte-identical. [Raster timing and regression bench](docs/PATCHER_VALIDATION.md#residual-arena-stage-local-raster-recovery). Physical hardware validation remains open.

The Saw arena (`0x16`) uses paired floor updates, restores the sprite upload address after an interrupt and defers late foreground copies. [AES and MVS pan results](docs/PATCHER_VALIDATION.md#saw-arena-floor-and-foreground)

The Water arena (`0x15`) now uses paired floor updates and schedules the foreground copy earlier. The shared Cage bank retains its original non-paired floor handler. [Water validation](docs/PATCHER_VALIDATION.md#water-arena-floor-and-foreground)

The `0x19`, `0x1A` (Satellite Beam) and `0x1B` (Skinhead) arenas also use the paired floor update. The stage-local residual raster correction preserves this timer configuration and leaves Satellite Beam unchanged. [Measurements](docs/PATCHER_VALIDATION.md#additional-arena-floor-timing)

**Death Match transition regression:** historic AES qualification covered 256 directed transitions on native MAME and simulated C32 layouts. December 26 live MAME C32 testing completed all 128 MVS directed edges (64 per speed) with native bank proof, plus 44 critical-context handoffs. Both historical one-frame floor errors (12/28 px) recur in the critical walks: the combined gate FAILS. Input-only full-life gameplay also ran on AES/MVS in both game modes: seven of eight final-observer cases passed, including a natural MVS Continue; AES Death Match reported a 10 px floor alert. The exact standard payload has now also been rebuilt from both original versions: 32/32 controlled arena cases pass, 128/128 exhaustive MVS handoffs pass and 44/44 critical MVS handoffs complete with the same 12/28 px faults, and 13/16 input-only matches pass the combined gate (all eight Normal and five DM). Four additional MVS versus matches and a natural Turbo Continue pass (18/21 targeted standard-layout scenarios overall). Three AES DM matches expose 10–15 px floor errors during long rounds. The baseline now preserves 96 screenshots and 96 VRAM checkpoints, and a strict comparator blocks unreviewed graphics differences. Full 3,344-case natural coverage, audio and physical timing remain unqualified. [Standard visual baseline](docs/MAME_STANDARD_VISUAL_BASELINE_2026-12-26.md). The published IPS is unchanged. [Live results and reproduction](docs/MAME_LIVE_RECOVERY_2026-12-26.md) · [Natural qualification](docs/NATURAL_GAMEPLAY_QUALIFICATION.md) · [Historical matrix](docs/DEATHMATCH_TRANSITION_MATRIX_2026-12-20.md).

### Current release and hardware verification

- **January 1, 2027 — R18:** isolated bounded CPU Death Match recovery. Directed AES/MVS falls and human recovery controls; no new sprite, VBlank, HUD, raster or audio experiment is included. [R18 evidence](docs/MISTER_FIELD_R18_2027-01-01.md).

- **January 1, 2027 — R17:** isolated victory dialogue margin correction. 1,100 paired visual captures and four byte-identical combat replays; both A/B stock exports verified. Other experimental timing and HUD changes are excluded. [R17 evidence](docs/MISTER_FIELD_R17_2027-01-01.md).

- **January 1, 2027 — R16 tools refresh (historical):** updated the ROM-free test bench and
  patcher integrity check (`python WHPR_Patcher.py --check-kit`). Both original
  A/B input paths use the unchanged December 28 game payload. The strict raster
  and cadence gate remains open; rejected R16 game-code experiments are not
  included. [Original field issue status](docs/WHPR_INITIAL_BUGS_2027-01-01.md)
  · [R16 results](docs/MISTER_FIELD_R16_2027-01-01.md).

- ROM/IPS release: **January 1, 2027 — R18 bounded CPU recovery plus the R17 and December 28 fixes**. [Current fingerprints](docs/PATCHER_VALIDATION.md#current-compact-kit).
- Latest transition qualification: [`b0f6018`](https://github.com/nic034/worldheroesperfectR/commit/b0f6018).
- Current NeoSD C32 export: SHA-256 `d9b06588724d0aed6d3e413506c8f61c11972648f4f6cf311eab4d42df6c317b`. The December 20 image is the historical hardware test reference; rebuild with the new kit for these fixes.
- **Physical NeoSD standard / AES:** a tester is expected to replay the reported Death Match reboot and complete natural-play campaigns. Results are pending; the R17 payload has not passed physical NeoSD qualification.

[Hardware acceptance checklist and version tracking](docs/NEOSD_HARDWARE_FOLLOWUP_2026-12-20.md) · [Revision log](CHANGELOG.md)

### Supported WHP inputs

| Version | Tested source archive | C1 CRC-32 | MAME 0.276 stock audit |
|---|---|---|---|
| A | `WHP.zip` (legacy dump) | `aecd5bb1` | Reports the six MAME C-ROMs missing |
| B | `whp_v2.zip` (MAME `whp` set) | `cd30ed9b` | Passes as `whp.zip` |

Each archive contains 14 ROMs. The two dumps share the 2 MiB P1 program (CRC-32 `afaa4702`) and differ in C1–C6. The patcher detects the version by the ROM contents and produces the same WHP R exports for either input. [Complete size and CRC-32 table](patches/README.md#supported-whp-inputs) · [Stock MAME audit](patches/README.md#mame-audit-of-the-original-set)

### Output files

| Platform | Output |
|---|---|
| MAME AES / MVS | `whpdm.zip` and `neogeo.xml` |
| NeoSD / NeoSD Pro | `WHPR_NeoSD_C32.neo` — GUI export enabled by default |
| Geolith / MiSTer | `WHPR.neo` |
| Darksoft MultiAES / MultiMVS | `WHPR_Darksoft.zip` — enable the matching export |
| BackBit Platinum MVS | `WHPR_BackBit.zip` — enable the matching export |

### MAME

Keep the generated `whpdm.zip` and `neogeo.xml` together in `OUT` and supply your own BIOS archives in `bios`. The patched software-list entry is `whpdm`. The commands below were verified with MAME 0.276 on AES with UniBIOS 4.0 and on MVS with the Europe BIOS.

```sh
mame -hashpath OUT -rompath "OUT;bios" -verifysoftware neogeo
mame aes -bios unibios40 -cart whpdm -hashpath OUT -rompath "OUT;bios"
mame neogeo -bios euro whpdm -hashpath OUT -rompath "OUT;bios"
```

### NeoSD

Build a fresh `WHPR_NeoSD_C32.neo` with the current IPS kit. The GUI selects **Include NeoSD C32 export (sprite tile compatibility)** by default. Flash the generated `.neo` from the cartridge menu. [Release checksums and test coverage](docs/PATCHER_VALIDATION.md#current-compact-kit)

### Geolith / MiSTer

For Geolith and MiSTer, use `OUT/WHPR.neo`, not the NeoSD C32 export. A single-module MiSTer setup requires **128 MiB SDRAM** for this layout. On MiSTer, put the file in `games/NeoGeo` and load it with the [Neo Geo core](https://github.com/MiSTer-devel/NeoGeo_MiSTer#installation).

The Geolith test used 0.5.1 and actual joypad inputs. Its in-game MVS DATA SAVE prompt is suppressed without disabling the emulator card device; AES save acceptance and subsequent combat audio were verified. The reported initial USA/EU silence could not be reproduced on the tested BIOS/core configuration. The dedicated [cold-start and mute gate](docs/GEOLITH_COLD_AUDIO_GATE_2026-12-28.md) passed 36/36 profiles (72 cold/reset first fights), including Western Death Match/Turbo, existing card saves and a pristine upstream core. It separated raw PCM from an intentionally muted simulated output; the reporter's actual frontend and output device remain unverified. Use the [current WHPR.neo SHA-256](docs/PATCHER_VALIDATION.md#current-compact-kit) to identify the build. Death Match audio, including the Satellite Beam laser effects, is not yet qualified on MiSTer. See the [MiSTer audio test](docs/MISTER_AUDIO_VALIDATION.md) for a comparison procedure and what to record.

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

- [Revision history and kit fingerprints](CHANGELOG.md)
- [ROM architecture and memory map](docs/ARCHITECTURE.md)
- [Patcher, export and release validation](docs/PATCHER_VALIDATION.md)
- [Death Match oil-arena visual correction and emulator evidence](docs/DEATHMATCH_VISUAL_FIX_2026-12-20.md)
- [Release test bench and JSON reports](docs/PATCHER_VALIDATION.md#current-main-release-audit)
- [Combat cadence and slowdown benchmark](docs/PATCHER_VALIDATION.md#combat-performance)
- [Decor and floor observer regression gates](docs/PATCHER_VALIDATION.md#decor-observer-regression-gates), including speed verification and the reserved-palette check
- [Startup, title and menu tests](docs/STARTUP_LOGO_VALIDATION.md)
- [Hardware compatibility bench](docs/HARDWARE_BENCH.md) and [field procedure](docs/HARDWARE_FIELD_TEST.md)
- [Gameplay reports and open work](docs/SUITE.md)
- [Twentieth-fighter engine preparation and memory capacity, compact animation/event VM and bounded-command performance tests (ID 20 remains disabled)](docs/ROSTER_INTEGRATION.md#phase-10-bounded-command-lookup-and-performance-regression-gates-2026-12-19)

Historical MAME measurements recorded raster and sprite-list limitations, including floor-lettering shifts on Exploding Spike and Skinhead. See the [Death Match graphics bench](docs/CROM_DEATHMATCH_BENCH.md#décalage-du-texte-au-sol-des-rings) for the measured results.

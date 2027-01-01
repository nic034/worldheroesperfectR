# WHP R patch kit

Use [WHPR_IPS.zip](WHPR_IPS.zip) with your original WHP ZIP. The kit contains both IPS stages, their manifest, the Python patcher, the MAME software list and a short installation guide.

The [revision log](../CHANGELOG.md) distinguishes ROM and IPS releases from
later MAME validation updates and records the current kit fingerprints.

## January 1, 2027 — R17 patcher refresh

Run `python WHPR_Patcher.py --check-kit` to validate the pinned published
IPS stages, manifest, C32 overlay, XML and matching embedded patcher before
using an original ROM. It creates no output. The game payload includes only the R17 victory dialogue margin data fix on
top of the December 28 palette guard. Experimental R16 timing changes and
the R1 saw-HUD candidate are excluded. [R17 evidence](../docs/MISTER_FIELD_R17_2027-01-01.md). PASS verifies data integrity,
not hardware or full gameplay qualification.
[Field issue tracking](../docs/WHPR_INITIAL_BUGS_2027-01-01.md).

## Install

1. Install Python 3.9 or later with Tkinter for the graphical patcher.
2. Keep `WHPR_IPS.zip` in a writable folder. Extract `WHPR_Patcher.py` from it to the same folder.
3. Open `WHPR_Patcher.py`, use **Browse** to select your original WHP ZIP, and click **PATCH & VERIFY ROM**.
4. After **PASS**, open `OUT` next to the script. It contains `whpdm.zip`, `neogeo.xml`, `WHPR.neo` and the selected optional exports. The GUI selects the NeoSD C32 export by default when the kit supports it.

For the command line, choose the example that matches your input file. Add `--neosd` to also export NeoSD C32.

```sh
# Version A
python WHPR_Patcher.py --apply "/path/to/WHP.zip"
# Version B
python WHPR_Patcher.py --apply "/path/to/whp_v2.zip"
```

**December 28 Geolith update:** sound is restored after the BIOS-to-cartridge warm reset; game-level memory-card saving is not offered in MVS, while AES saving remains enabled. Hanzou → Zeus is now one Down press, and Up returns to Hanzou. [Qualification](../docs/GEOLITH_NAVIGATION_CARD_RELEASE_2026-12-28.md).

The kit includes the NeoSD title fixes, the Death Match Continue and combat timing fixes, and improved MVS MODE SELECT text contrast. It also restores immediate native direction decoding in both Standard and Turbo, correcting unreliable diagonal jumps and movement. It reduces intermittent MVS floor offsets, lowers the damage of selected Zeus and NEO-DIO attacks, and centers Zeus in PLAYER SELECT. In Death Match, the timer appears once the fighters are visible and Satellite Beam uses an alternate sound voice when needed. [Current release fingerprints and results](../docs/PATCHER_VALIDATION.md#current-compact-kit)

The oil-arena (`0x15`) update prevents status glyphs from appearing over the Death Match life bar and preserves Japanese victory-quote colours. The same compact program size and NeoSD C32 sprite layout are retained. The AES/MVS MAME visual tests passed; the [visual-fix report](../docs/DEATHMATCH_VISUAL_FIX_2026-12-20.md) records the strict bank-register alerts and the physical NeoSD check still needed.

The 20 December combined release restores the Death Match bank-0 handoff
before fighter endings, clears Jack's stale camera-layer flag on that route,
and lets Zeus reach the shared credits. It also restores the cross-bank raster
classifier for stages `0x17` and `0x18`. The 2 MiB P1, 6 MiB P2, compact bank
layout and existing C32 sprite relocation remain within their checked bounds.
Zeus does not have a new character-specific ending scene.
[Current release tests and exact fingerprints](../docs/PATCHER_VALIDATION.md#combined-ending-and-bank-handoff-release-20-december-2026).

**NeoSD AES reboot regression:** the reported Janne/Rasputin → Erick
transition out of Exploding Spike (`0x17`) was reproduced on the earlier
optimized ROM and passed on this corrected kit, including a natural first
combat and a simulated C32 alias replay. A directed Zeus/Janne C32 replay
matching the reported outgoing arena and pairing also fails on the old kit
and passes on this corrected kit. Fuuma’s ring transition and both
accelerated 12-win campaigns also passed. Physical NeoSD and full natural
campaign confirmation remain open. [Regression evidence](../docs/RASTER_TRANSITION_JANNE_FUUMA_2026-12-20.md).

The full directed AES arena transition matrix now passes in both speeds on
the normal and simulated C32 layouts (256/256). The MVS targeted matrix
passes 54 next-fight transitions; two historical floor offsets remain open.
All export formats pass data-level checks. No change to IPS bytes was needed.
[Matrix and export report](../docs/DEATHMATCH_TRANSITION_MATRIX_2026-12-20.md).

**Historical C32 hardware test reference (December 20):** the dated 18:52:57 and 19:16:07
CET exports of 20 December 2026 are byte-identical (84,283,392 bytes),
SHA-256 `46f9fbfbefee80ae6ca11b635b5a8a8b6d82d32d16f7f10a80f28764d260458e`.
The physical standard NeoSD/AES retest is pending. Those two historical exports are identical. Build the new kit to obtain the December 28 fixes. See the [hardware
acceptance checklist](../docs/NEOSD_HARDWARE_FOLLOWUP_2026-12-20.md)
and [revision log](../CHANGELOG.md) for the current state.

| Target | File and installation |
|---|---|
| MAME AES and MVS | Keep `whpdm.zip` and `neogeo.xml` together. [Launch commands](../README.md#mame) |
| Geolith | Load the standard `OUT/WHPR.neo`, not the C32 export. In-game memory-card saves are disabled in MVS only. |
| MiSTer FPGA | Copy `OUT/WHPR.neo` to `games/NeoGeo` and load it with the Neo Geo core. Do not select the NeoSD C32 export. [MiSTer setup and known test limits](../README.md#geolith--mister) |
| NeoSD / NeoSD Pro | Keep **Include NeoSD C32 export (sprite tile compatibility)** checked, then copy `WHPR_NeoSD_C32.neo` to the root of the FAT32 microSD card. Flash that file from the menu. [Terraonion manual](https://shop.terraonion.com/media/public/shop/products/manuals/NeoSD_PRO_AES_Manual.pdf#page=2) |
| Darksoft MultiAES and MultiMVS | Enable Darksoft export, then copy the `whpr` folder from `WHPR_Darksoft.zip` to `games/` on the microSD card. [Darksoft guide](https://www.arcade-projects.com/threads/how-to-convert-files-to-work-with-neogeo-multi.24393/) |
| BackBit Platinum MVS | Enable BackBit export, then extract the six files from `WHPR_BackBit.zip` to a game folder on the microSD card. [BackBit product specifications](https://store.backbit.io/product/backbit-platinum-mvs/) |

## Supported WHP inputs

Version A is the legacy dump tested as `WHP.zip`. Version B matches MAME's original World Heroes Perfect `whp` set and was tested as `whp_v2.zip`. The patcher accepts renamed ZIPs and detects the version from the six C-ROM checksums. Its log shows `WHP source version A verified.` or `WHP source version B verified.` after the base stage.

The table lists the 14 uncompressed ROMs in each tested archive. P1, S1, M1, V1–V3, C7 and C8 are identical between the two dumps. The shared P1 SHA-1 is `83d122fddf17d4774353abf4a0655f3939f7b752`. [MAME Neo Geo software list](https://github.com/mamedev/mame/blob/master/hash/neogeo.xml)

| ROM | Version A member | A size | A CRC-32 | Version B member | B size | B CRC-32 |
|---|---|---:|---|---|---:|---|
| P1 | `090-p1.rom` | 2 MiB | `afaa4702` | `090-p1.p1` | 2 MiB | `afaa4702` |
| S1 | `090-s1.rom` | 128 KiB | `174a880f` | `090-s1.s1` | 128 KiB | `174a880f` |
| M1 | `090-m1.rom` | 128 KiB | `28065668` | `090-m1.m1` | 128 KiB | `28065668` |
| V1 | `090-v1.rom` | 2 MiB | `30cf2709` | `090-v1.v1` | 2 MiB | `30cf2709` |
| V2 | `090-v2.rom` | 2 MiB | `b6527edd` | `064-v2.v2` | 2 MiB | `b6527edd` |
| V3 | `090-v3.rom` | 2 MiB | `1908a7ce` | `090-v3.v3` | 2 MiB | `1908a7ce` |
| C1 | `090-c1.rom` | 4 MiB | `aecd5bb1` | `090-c1.c1` | 4 MiB | `cd30ed9b` |
| C2 | `090-c2.rom` | 4 MiB | `7566ffc0` | `090-c2.c2` | 4 MiB | `10eed5ee` |
| C3 | `090-c3.rom` | 4 MiB | `52ac82aa` | `064-c3.c3` | 2 MiB | `436d1b31` |
| C4 | `090-c4.rom` | 4 MiB | `e55832d1` | `064-c4.c4` | 2 MiB | `f9c8dd26` |
| C5 | `090-c5.rom` | 4 MiB | `b3b49535` | `064-c5.c5` | 2 MiB | `8e34a9f4` |
| C6 | `090-c6.rom` | 4 MiB | `360f3799` | `064-c6.c6` | 2 MiB | `a43e4766` |
| C7 | `090-c7.rom` | 2 MiB | `59d97215` | `064-c7.c7` | 2 MiB | `59d97215` |
| C8 | `090-c8.rom` | 2 MiB | `fc092367` | `064-c8.c8` | 2 MiB | `fc092367` |

The base stage converts version A's C1–C6 to the MAME layout. For version B it verifies the six ROMs directly by size, CRC-32 and SHA-1. Both paths feed identical base data into the final IPS stage and produce the same output contents for the same export options. [Validation results](../docs/PATCHER_VALIDATION.md#death-match-continue)

### MAME audit of the original set

To audit version B in MAME 0.276, place a copy named `whp.zip` in `stock` and your `neogeo.zip` BIOS in `bios`.

```sh
mame -listroms whp
mame -rompath "stock;bios" -verifyroms whp
```

Version B returns `romset whp [neogeo] is good`. With version A, this stock audit reports the six MAME C-ROMs as missing. To audit the patched output from either source, use `-verifysoftware neogeo` with the generated `neogeo.xml`. [MAME command-line reference](https://docs.mamedev.org/commandline/commandline-all.html) · [WHP R audit and launch commands](../README.md#mame)

## Flash cartridge exports

The NeoSD C32 option relocates the imported MODE SELECT and Death Match sprite tiles below 32 MiB to avoid the address alias reproduced in the MAME bench. It keeps the 8 MiB compact PROM and the 64 MiB C region declared in the NEO header. [NeoSD firmware and hardware notes](../README.md#neosd)

```sh
python WHPR_Patcher.py --apply /path/to/WHP.zip --neosd
```

For BackBit and Darksoft, select **Include BackBit Platinum MVS export**, **Include Darksoft Neo Geo Multi export**, or both. The two checkboxes correspond to `--backbit` and `--darksoft` on the command line.

```sh
python WHPR_Patcher.py --apply /path/to/WHP.zip --backbit --darksoft
```

The compact kit uses an 8 MiB PROM and a 64 MiB C region. The Darksoft package includes the `fpga` setting `10`, which enables standard program banking and full sprite addressing. The patcher also accepts earlier IPS kits for MAME and NEO. [Validation](../docs/PATCHER_VALIDATION.md#cross-format-verification)

## Repository files

| File | Purpose |
|---|---|
| [WHPR_IPS.zip](WHPR_IPS.zip) | Complete download with the two IPS stages and release manifest |
| [WHPR_Patcher.py](WHPR_Patcher.py) | Standalone copy of the bundled GUI and CLI patcher |
| [neogeo.xml](neogeo.xml) | Standalone copy of the bundled MAME software list |
| [SHA256SUMS](SHA256SUMS) | SHA-256 checksums for the kit, patcher, software list |
| `README.md` | Installation guide |

## Verify the download

Run the check from this directory after downloading the files listed above.

```sh
sha256sum -c SHA256SUMS
```

On Windows, run `Get-FileHash WHPR_IPS.zip, WHPR_Patcher.py, neogeo.xml -Algorithm SHA256`
in PowerShell and compare the results with `SHA256SUMS`.

## Troubleshooting

| Message | What to check |
|---|---|
| `WHPR_IPS.zip not found beside the script` | Place the complete kit next to the script under that filename. |
| `Incomplete or unsupported WHP C-ROM set` | Match all six C-ROMs to the same version in the [CRC-32 table](#supported-whp-inputs). |
| `expected one source CRC` | Check that the selected archive contains one copy of each required source ROM. |
| `IPS bundle integrity failure` | Download the kit again and compare its SHA-256 with the release checksums. |
| `OUT already contains a release file` | Move the previous `OUT` folder before applying the kit again. |
| `Cannot write OUT or read input` | Move the kit and stock archive to a writable folder, such as Documents. |

## Validation

The current kit SHA-256 is
`5991bc1702350f4942babdb45d31962e7d6044a2095f6df7fc483cf3e19021f4`.
The new kit verifies all 24 chips, the software list and both NEO checksums; see the [December 28 palette validation](../docs/GEOLITH_DM_PALETTE_2026-12-28.md) and [earlier audio/card/navigation validation](../docs/GEOLITH_NAVIGATION_CARD_RELEASE_2026-12-28.md). The historical December 20 campaign and gameplay results below remain historical; physical qualification of this new kit is pending. The standalone kit, patcher and software list hashes are in
[SHA256SUMS](SHA256SUMS). The accelerated result-path matrix qualifies
684/684 cells with an exact ROM-delta transfer and 64/64 direct final-ROM
smoke cells; these fixtures do not simulate full-health fights. On the final
ROM, all 76/76 accelerated solo J1 campaigns passed across Normal/Death Match
and AES/MVS, including endings, credits, Game Over and title return. The
complementary 228/228 winner routes also passed, bringing qualified accelerated
result paths to 912/912. All 38/38 AES solo J2 campaigns also reached their
ending, Game Over and title; a MVS solo J2 route was not established by the
tested Euro BIOS credit inputs. The C32 comparison passed 60/60 AES and 52/52
MVS runs. The strict ordered-pair grid qualified 1,444/1,444 native combat
entries on the final ROM (180 stable frames each), including three
pre-selection MAME `IN5` failures whose routes each passed twice on unchanged
inputs. Seven replays retained one more `IN5`. Natural full bouts and every
arena are outside this grid's scope; see the
[pairwise report](../docs/PAIRWISE_COMBAT_MATRIX_2026-12-20.md).
[Current-release tests and evidence](../docs/PATCHER_VALIDATION.md#combined-ending-and-bank-handoff-release-20-december-2026).

The C32 export keeps the 64 MiB declared C region and an 84,283,392-byte NEO
file while keeping every referenced imported tile below 32 MiB. NeoSD uses
`WHPR_NeoSD_C32.neo`; MiSTer uses the standard `WHPR.neo`. Physical NeoSD,
MiSTer, AES and MVS testing is still open. The strict bank-register contract
still reports inherited byte writes to mirrored address `0x2FFFFE`.

The kit includes the Standard and Turbo selector on PLAYER SELECT. After confirming the fighters, press Up for Standard or Down for Turbo, and press A to confirm. Player 1 sets a single speed for both players in versus. [Speed selection and MAME results](../docs/PATCHER_VALIDATION.md#standard-and-turbo-in-the-ips-kit)

The kit retains the Jungle-specific HUD threshold and native SCB2 fill address recovery. The earlier stage-local residual raster update also corrected floor offsets in `0x17` (Exploding Spike), `0x19` and `0x1B` (Skinhead), with 212 new P2 bytes relative to its predecessor. All other chips and the existing NeoSD C32 IPS overlay are unchanged. [Current timing and regression gate](../docs/PATCHER_VALIDATION.md#residual-arena-stage-local-raster-recovery). Both original stock input variants rebuild the same compact program and C32 export. Physical hardware qualification remains open.

The same IPS kit updates the floor and foreground timing in the Saw arena (`0x16`). Use the current kit to rebuild any supported export from either original WHP input. [Pan and regression results](../docs/PATCHER_VALIDATION.md#saw-arena-floor-and-foreground)

The Water update (`0x15`) changes only 204 bytes in the compact P2. The standard and NeoSD C32 builds retain the same graphics and audio; both supported stock versions rebuild identical outputs. [Validation](../docs/PATCHER_VALIDATION.md#water-arena-floor-and-foreground)

The following compact P2 update extends the floor correction to stages `0x19`, `0x1A` and `0x1B` while keeping P1, the other banks and all C/S/M/V ROMs unchanged. [Validation](../docs/PATCHER_VALIDATION.md#additional-arena-floor-timing)

The [current-main audit](../docs/PATCHER_VALIDATION.md#current-main-release-audit) verifies the shipped ZIP, manifests, IPS syntax, standalone copies and release fingerprints. For a full local run with all exports, use `python tools/build/audit_release.py --stock /path/to/WHP.zip` from the repository root. Add `--bios-dir /path/to/bios` to exercise MAME AES and MVS (MAME must be installed). Native hardware validation is separate.

The oil-arena visual correction passed the 38-scenario Death Match matrix on both AES and MVS, a four-arena focused matrix on each, and a C32 alias replay on both. The hardware-contract Continue bench still returns **FAIL** for byte writes to the bank-register mirror at `0x2FFFFE`; this behavior was already present before the visual correction. The two versus runs also lack the bench's solo Continue-screen coverage. [Results and limits](../docs/PATCHER_VALIDATION.md#oil-arena-fix-rows-and-japanese-victory-quote)

See the [compact kit checksums and test coverage](../docs/PATCHER_VALIDATION.md). For a reported missing startup logo on MiSTer, use the [current compact release startup bench](../docs/STARTUP_LOGO_VALIDATION.md). The earlier SCB1 v2 report below does not establish title visibility on the current MiSTer core.

### MAME regression results

The earlier compact IPS kit was tested with MAME 0.276 on AES with UniBIOS 4.0 and on MVS with the Europe BIOS. The title animation, both game modes, program banking, all eight Death Match arenas and all five offensive trap scenarios passed. Twelve additional cold boots and four warm resets also passed.

The historical regression suite passed 30 of 38 scenarios per platform. All eight arena background and raster scenarios still reported anomalies. In a separate 1,500-frame active combat replay per ring and platform, the maximum floor text displacement was 10 px (AES) and 37 px (MVS) on Exploding Spike, and 15 px (AES) and 90 px (MVS) on Skinhead. These results cover emulation. Physical NeoSD validation remains open.

That earlier compact `WHPR_IPS.zip` has SHA-256 `10ba1a1cd2cbd9a8828e9b02096e96266f880727172baeed3f866658e2f944cc`. The [MAME test runner](../tools/mame/test_modes.py) can use the generated `whpdm.zip` directly for the arena tests.

### VRAM, sprites and Continue

The hardware bench passed 52 synthetic controls under MAME 0.276 on AES and
MVS. The controls detected injected VRAM corruption, an inconsistent LSPC
address and an out-of-range sprite tile. These results validate the bench.
The Death Match Continue fix was added to the earlier title-screen build.
[Hardware bench and evidence](../docs/HARDWARE_BENCH.md#vram-and-sprites)

To capture the selector before and after Continue, rebuild the kit into `OUT`,
put the matching BIOS archives in `bios`, and run from the repository root.

```sh
python tools/mame/hardware_bench.py run --rompath "OUT;bios" --hashpath OUT --case continue_solo --case continue_versus --output work/hardware-continue
```

Use a new output directory for each run. The AES and MVS solo and versus Continue
routes log gameplay `PASS` in MAME, while the strict hardware-contract verdict
remains **FAIL** for the bank-register mirror writes described above. The MVS
LEVEL/CREDIT contrast is improved in the current kit. Physical verification
remains open.
[Version B replay](../docs/PATCHER_VALIDATION.md#version-b-mame-replay) · [GitHub issue #7](https://github.com/nic034/worldheroesperfectR/issues/7)

### SCB1 v2 validation

The [SCB1 v2 report](../docs/RELEASE_RESTORATION.md#scb1-v2-raster-release) covers the MAME and MiSTer bench. Physical render and audio testing remain open.

For this revision's 8 MiB program map and stage banking results, see the [validation notes](../docs/PATCHER_VALIDATION.md#death-match-stage-banking).

Use the emitted `neogeo.xml` with MAME. It declares the standard `rom` cartridge slot. This fixes repeat BIOS resets seen on MVS cold boots with MAME 0.276 and older software lists. [Trace and qualification](../docs/STARTUP_LOGO_VALIDATION.md#mvs-cold-boot)

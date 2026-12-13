# WHP R patch kit

Use [WHPR_IPS.zip](WHPR_IPS.zip) with your original WHP ZIP. The kit contains both IPS stages, their manifest, the Python patcher, the MAME software list and a short installation guide.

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

The kit includes the NeoSD title fixes, the Death Match Continue and combat timing fixes, and improved MVS MODE SELECT text contrast. It reduces intermittent MVS floor offsets, lowers the damage of selected Zeus and NEO-DIO attacks, and centers Zeus in PLAYER SELECT. [Current release fingerprints and results](../docs/PATCHER_VALIDATION.md#current-compact-kit)

| Target | File and installation |
|---|---|
| MAME AES and MVS | Keep `whpdm.zip` and `neogeo.xml` together. [Launch commands](../README.md#mame) |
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

## Playtest overlays

Place `WHPR_Preview.py`, `WHPR_Previews.json` and `WHPR_Patcher.py` in the same folder. Rebuild a fresh `OUT` with `WHPR_IPS.zip` using either supported WHP input. Then run one of these commands from that folder.

```sh
python WHPR_Preview.py OUT OUT_Turbo turbo
python WHPR_Preview.py OUT OUT_Jungle jungle
python WHPR_Preview.py OUT OUT_Satellite satellite
python WHPR_Preview.py OUT OUT_Intro intro
python WHPR_Preview.py OUT OUT_MiSTer mister
```

Each command produces a separate `whpdm.zip`, matching `neogeo.xml` and standard `.neo` file. The Turbo output also contains the symbol map used by the MAME bench. Each overlay verifies its base and output fingerprints. For physical MiSTer testing, record the Neo Geo core version and the SHA-256 printed by the tool. Use the regular kit's C32 export for NeoSD.

| Overlay | MAME validation and current limits |
|---|---|
| `turbo` | Standard or Turbo after fighter confirmation. P1 selects for both in versus. Turbo increases walking displacement by 12.5%, excluding the water glide. The three experimental recovery changes are available only in the source build. [Tests](../docs/PATCHER_VALIDATION.md#native-standard--turbo-selector) |
| `jungle` | Updated column renderer and matching VRAM resume maps in all five Death Match banks. Shark Upper missed updates went from 107 to 94 on AES and from 103 to 96 on MVS. The 16 arena/BIOS replays had zero invalid VRAM resumes. Floor offsets persisted in arena `0x16`. [Tests](../docs/PATCHER_VALIDATION.md#jungle-raster-isolation) |
| `satellite` | Routes the `A3` effect through voices 5 and 6. MAME started all ten `A3` dispatches on AES and MVS. Use `WHPR_satellite_Preview.neo` to compare against the standard build on MiSTer. [Audio bench and capture procedure](../docs/MISTER_AUDIO_VALIDATION.md) |
| `intro` | Shows `199` when the Death Match intro lettering starts, with both fighters and the scenery on screen. Keeps the original countdown timing. Verified in all eight arenas on AES and MVS and after solo and versus Continue. [Frame comparison](../docs/PATCHER_VALIDATION.md#death-match-clock-at-round-entry) |
| `mister` | Combines the `intro` and `satellite` fixes in `OUT_MiSTer/WHPR_mister_Preview.neo`. Compare both fixes against the standard `WHPR.neo` on the same MiSTer core and BIOS. Physical MiSTer validation remains open. [Combined playtest results](../docs/PATCHER_VALIDATION.md#combined-mister-playtest) |

## Repository files

| File | Purpose |
|---|---|
| [WHPR_IPS.zip](WHPR_IPS.zip) | Complete download with the two IPS stages and release manifest |
| [WHPR_Patcher.py](WHPR_Patcher.py) | Standalone copy of the bundled GUI and CLI patcher |
| [neogeo.xml](neogeo.xml) | Standalone copy of the bundled MAME software list |
| [WHPR_Preview.py](WHPR_Preview.py), [WHPR_Previews.json](WHPR_Previews.json) | Optional Turbo, Jungle, Satellite Beam and intro clock patches |
| [SHA256SUMS](SHA256SUMS) | SHA-256 checksums for the kit, patcher, software list and playtest overlays |
| `README.md` | Installation guide |

## Verify the download

Run the check from this directory after downloading the files listed above.

```sh
sha256sum -c SHA256SUMS
```

On Windows, run `Get-FileHash WHPR_IPS.zip, WHPR_Patcher.py, neogeo.xml, WHPR_Preview.py, WHPR_Previews.json -Algorithm SHA256`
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

The [current-main audit](../docs/PATCHER_VALIDATION.md#current-main-release-audit) verifies the shipped ZIP, manifests, IPS syntax, standalone copies and release fingerprints. For a full local run with all exports, use `python tools/build/audit_release.py --stock /path/to/WHP.zip` from the repository root. Add `--bios-dir /path/to/bios` to exercise MAME AES and MVS (MAME must be installed). Native hardware validation is separate.

See the [compact kit checksums and test coverage](../docs/PATCHER_VALIDATION.md). For a reported missing startup logo on MiSTer, use the [current compact release startup bench](../docs/STARTUP_LOGO_VALIDATION.md). The earlier SCB1 v2 report below does not establish title visibility on the current MiSTer core.

### MAME regression results

The earlier compact IPS kit was tested with MAME 0.276 on AES with UniBIOS 4.0 and on MVS with the Europe BIOS. The title animation, both game modes, program banking, all eight Death Match arenas and all five offensive trap scenarios passed. Twelve additional cold boots and four warm resets also passed.

The historical regression suite passed 30 of 38 scenarios per platform. All eight arena background and raster scenarios still reported anomalies. In a separate 1,500-frame active combat replay per ring and platform, the maximum floor text displacement was 10 px (AES) and 37 px (MVS) on Exploding Spike, and 15 px (AES) and 90 px (MVS) on Skinhead. These results cover emulation. Physical NeoSD validation remains open.

The tested `WHPR_IPS.zip` has SHA-256 `10ba1a1cd2cbd9a8828e9b02096e96266f880727172baeed3f866658e2f944cc`. The [MAME test runner](../tools/mame/test_modes.py) can use the generated `whpdm.zip` directly for the arena tests.

### VRAM, sprites and Continue

The hardware bench passed 52 synthetic controls under MAME 0.276 on AES and
MVS. The controls detected injected VRAM corruption, an inconsistent LSPC
address and an out-of-range sprite tile. These results validate the bench.
The current IPS kit adds the Death Match Continue fix to the title-screen build.
[Hardware bench and evidence](../docs/HARDWARE_BENCH.md#vram-and-sprites)

To capture the selector before and after Continue, rebuild the kit into `OUT`,
put the matching BIOS archives in `bios`, and run from the repository root.

```sh
python tools/mame/hardware_bench.py run --rompath "OUT;bios" --hashpath OUT --case continue_solo --case continue_versus --output work/hardware-continue
```

Use a new output directory for each run. The AES and MVS solo and versus Continue
routes pass in MAME. The MVS LEVEL/CREDIT contrast is improved in the current kit.
Physical verification remains open.
[Version B replay](../docs/PATCHER_VALIDATION.md#version-b-mame-replay) · [GitHub issue #7](https://github.com/nic034/worldheroesperfectR/issues/7)

### SCB1 v2 validation

The [SCB1 v2 report](../docs/RELEASE_RESTORATION.md#scb1-v2-raster-release) covers the MAME and MiSTer bench. Physical render and audio testing remain open.

For this revision's 8 MiB program map and stage banking results, see the [validation notes](../docs/PATCHER_VALIDATION.md#death-match-stage-banking).

Use the emitted `neogeo.xml` with MAME. It declares the standard `rom` cartridge slot. This fixes repeat BIOS resets seen on MVS cold boots with MAME 0.276 and older software lists. [Trace and qualification](../docs/STARTUP_LOGO_VALIDATION.md#mvs-cold-boot)

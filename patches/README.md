# WHP R patch kit

Use [WHPR_IPS.zip](WHPR_IPS.zip) with your original WHP ZIP. The kit contains both IPS stages, their manifest, the Python patcher, the MAME software list and a short installation guide.

| Input version | Original ROM archive |
|---|---|
| A | Legacy dump, for example `WHP.zip` |
| B | MAME dump with the normalized C1–C6 sprite ROMs, for example `whp_v2.zip` |

The patcher detects the version by the ROM contents and logs it after verification. Both versions produce the same WHP R data.

1. Install Python 3.9 or later with Tkinter for the graphical patcher.
2. Keep `WHPR_IPS.zip` in a writable folder. Extract `WHPR_Patcher.py` from it to the same folder.
3. Open `WHPR_Patcher.py`, use **Browse** to select your original WHP ZIP, and click **PATCH & VERIFY ROM**.
4. After **PASS**, open `OUT` next to the script. It contains `whpdm.zip`, `neogeo.xml`, `WHPR.neo` and the selected optional exports. The GUI selects the NeoSD C32 export by default when the kit supports it.

The terminal command builds the standard outputs. Add `--neosd` to also export NeoSD C32.

```sh
python WHPR_Patcher.py --apply /path/to/WHP.zip
```

The kit includes the title-screen VRAM timing fix, the restored flare on the R and the Death Match Continue fix. [Validation results](../docs/PATCHER_VALIDATION.md#death-match-continue)

| Target | File and installation |
|---|---|
| MAME AES and MVS | Keep `whpdm.zip` and `neogeo.xml` together. [Launch commands](../README.md#mame) |
| NeoSD / NeoSD Pro | Keep **Include NeoSD C32 export (sprite tile compatibility)** checked, then copy `WHPR_NeoSD_C32.neo` to the root of the FAT32 microSD card. Flash that file from the menu. [Terraonion manual](https://shop.terraonion.com/media/public/shop/products/manuals/NeoSD_PRO_AES_Manual.pdf#page=2) |
| Darksoft MultiAES and MultiMVS | Enable Darksoft export, then copy the `whpr` folder from `WHPR_Darksoft.zip` to `games/` on the microSD card. [Darksoft guide](https://www.arcade-projects.com/threads/how-to-convert-files-to-work-with-neogeo-multi.24393/) |
| BackBit Platinum MVS | Enable BackBit export, then extract the six files from `WHPR_BackBit.zip` to a game folder on the microSD card. [BackBit product specifications](https://store.backbit.io/product/backbit-platinum-mvs/) |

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
| [SHA256SUMS](SHA256SUMS) | SHA-256 checksums for the kit, patcher and software list |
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
| `Incomplete or unsupported WHP C-ROM set` | Use a complete original version A or B archive. |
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
routes pass in MAME. The MVS LEVEL/CREDIT contrast issue is visible before and
after Continue. Physical verification remains open.
[Version B replay](../docs/PATCHER_VALIDATION.md#version-b-mame-replay) · [GitHub issue #7](https://github.com/nic034/worldheroesperfectR/issues/7)

### SCB1 v2 validation

The [SCB1 v2 report](../docs/RELEASE_RESTORATION.md#scb1-v2-raster-release) covers the MAME and MiSTer bench. Physical render and audio testing remain open.

For this revision's 8 MiB program map and stage banking results, see the [validation notes](../docs/PATCHER_VALIDATION.md#death-match-stage-banking).

Use the emitted `neogeo.xml` with MAME. It declares the standard `rom` cartridge slot. This fixes repeat BIOS resets seen on MVS cold boots with MAME 0.276 and older software lists. [Trace and qualification](../docs/STARTUP_LOGO_VALIDATION.md#mvs-cold-boot)

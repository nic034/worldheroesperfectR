# WHP R patch kit

Use [WHPR_IPS.zip](WHPR_IPS.zip) with your original `WHP.zip`. The kit contains both IPS stages, their manifest, the Python patcher, the MAME software list and a short installation guide.

1. Install Python 3.9 or later with Tkinter for the graphical patcher.
2. Keep `WHPR_IPS.zip` in a writable folder. Extract `WHPR_Patcher.py` from it to the same folder.
3. Open `WHPR_Patcher.py`, use **Browse** to select your original `WHP.zip`, and click **PATCH & VERIFY ROM**.
4. After **PASS**, open `OUT` next to the script. It contains `whpdm.zip`, `neogeo.xml` and `WHPR.neo`.

The terminal command applies the same patch.

```sh
python WHPR_Patcher.py --apply /path/to/WHP.zip
```

| Target | File and installation |
|---|---|
| MAME AES and MVS | Keep `whpdm.zip` and `neogeo.xml` together. [Launch commands](../README.md#mame) |
| NeoSD Pro | Copy `WHPR.neo` to the root of the FAT32 microSD card. [Terraonion manual](https://shop.terraonion.com/media/public/shop/products/manuals/NeoSD_PRO_AES_Manual.pdf#page=2) |
| Darksoft MultiAES and MultiMVS | Enable Darksoft export, then copy the `whpr` folder from `WHPR_Darksoft.zip` to `games/` on the microSD card. [Darksoft guide](https://www.arcade-projects.com/threads/how-to-convert-files-to-work-with-neogeo-multi.24393/) |
| BackBit Platinum MVS | Enable BackBit export, then extract the six files from `WHPR_BackBit.zip` to a game folder on the microSD card. [BackBit product specifications](https://store.backbit.io/product/backbit-platinum-mvs/) |

## Flash cartridge exports

Select **Include BackBit Platinum MVS export**, **Include Darksoft Neo Geo Multi export**, or both. The two checkboxes correspond to `--backbit` and `--darksoft` on the command line.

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
| `README.md` | Installation guide |

## Troubleshooting

| Message | What to check |
|---|---|
| `WHPR_IPS.zip not found beside the script` | Place the complete kit next to the script under that filename. |
| `expected one source CRC` | Use an original WHP ROM archive. The patcher identifies each chip by its CRC32. |
| `IPS bundle integrity failure` | Download the kit again and compare its SHA-256 with the release checksums. |
| `OUT already contains a release file` | Move the previous `OUT` folder before applying the kit again. |
| `Cannot write OUT or read input` | Move the kit and stock archive to a writable folder, such as Documents. |

## Validation

The [current-main audit](../docs/PATCHER_VALIDATION.md#current-main-release-audit) verifies the shipped ZIP, manifests, IPS syntax, standalone copies and release fingerprints. For a full local run with all exports, use `python tools/build/audit_release.py --stock /path/to/WHP.zip` from the repository root. Add `--bios-dir /path/to/bios` to exercise MAME AES and MVS (MAME must be installed). Native hardware validation is separate.

See the [compact kit checksums and test coverage](../docs/PATCHER_VALIDATION.md). For a reported missing startup logo on MiSTer, use the [current compact release startup bench](../docs/STARTUP_LOGO_VALIDATION.md). The earlier SCB1 v2 report below does not establish title visibility on the current MiSTer core.

### SCB1 v2 validation

The [SCB1 v2 report](../docs/RELEASE_RESTORATION.md#scb1-v2-raster-release) covers the MAME and MiSTer bench. Physical render and audio testing remain open.

For this revision's 8 MiB program map and stage banking results, see the [validation notes](../docs/PATCHER_VALIDATION.md#death-match-stage-banking).

Use the emitted `neogeo.xml` with MAME. It declares the standard `rom` cartridge slot. This fixes repeat BIOS resets seen on MVS cold boots with MAME 0.276 and older software lists. [Trace and qualification](../docs/STARTUP_LOGO_VALIDATION.md#mvs-cold-boot)

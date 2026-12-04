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

Keep `whpdm.zip` and `neogeo.xml` together for [MAME](../README.md#mame). For [NEO loaders](../README.md#neosd--geolith--mister), use `WHPR.neo`.

## BackBit Platinum MVS

Select **Include BackBit Platinum MVS export**, or add `--backbit` on the command line. The compact kit writes `OUT/WHPR_BackBit.zip` alongside the MAME and NEO files. Extract the six files into a game folder on the BackBit microSD card.

```sh
python WHPR_Patcher.py --apply /path/to/WHP.zip --backbit
```

The compact kit fits the cartridge's 8 MiB PROM. The patcher also accepts earlier IPS kits for MAME and NEO. It rejects BackBit export for their 9 MiB program when NeoDecode's padding rule cannot reduce it. [BackBit product specifications](https://store.backbit.io/product/backbit-platinum-mvs/) · [Validation](../docs/PATCHER_VALIDATION.md#backbit-platinum-mvs)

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

See the [current release checksums](../docs/RELEASE_RESTORATION.md#zeus-saturn-and-mode-select-audio) and [IPS kit verification](../docs/PATCHER_VALIDATION.md).

### SCB1 v2 validation

The [SCB1 v2 report](../docs/RELEASE_RESTORATION.md#scb1-v2-raster-release) covers the MAME and MiSTer bench. Physical render and audio testing remain open.

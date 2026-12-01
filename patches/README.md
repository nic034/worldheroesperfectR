# WHPR IPS Patcher

Use the complete kit with your original `WHP.zip` to install the animated title reveal.

## Files in this directory

| File | Purpose |
|---|---|
| [WHPR_IPS.zip](WHPR_IPS.zip) | Complete kit with both IPS stages, release manifest, patcher, MAME software list and `README.txt` |
| [WHPR_Patcher.py](WHPR_Patcher.py) | Python GUI and CLI patcher. Use it with the complete ZIP alongside it. |
| [neogeo.xml](neogeo.xml) | MAME software list for this release. The patcher writes the matching copy to `OUT`. |
| [WHPR_Raster_MiSTer.ips](WHPR_Raster_MiSTer.ips) | SCB1 v2 test delta for the title-reveal `WHPR.neo` |
| [WHPR_Raster_Patcher.py](WHPR_Raster_Patcher.py) | Applies the test delta and verifies the input, patch and output hashes |
| `README.md` | This installation and troubleshooting guide |

The patcher reads `base.zip` (19 IPS files), `final.zip` (16 IPS files) and `release.json` directly from `WHPR_IPS.zip`. The P1 and P2 deltas are `whpr-p1.p1.ips` and `whpr-p2.p2.ips` inside `final.zip`. Both are applied automatically. Use the complete ZIP as downloaded. [Release checksums](../docs/RELEASE_RESTORATION.md#title-reveal-release).

## Installation

1. Install Python 3.9 or later. The graphical interface requires Tkinter.
2. Keep [`WHPR_IPS.zip`](WHPR_IPS.zip) in a writable folder and extract only `WHPR_Patcher.py` alongside it. Place your original `WHP.zip` there or select it from another folder.
3. Open `WHPR_Patcher.py`, select the original `WHP.zip` with **Browse** and click **PATCH & VERIFY ROM**.
4. Check for `Release: animated title reveal.` followed by PASS. The verified files appear in `OUT` next to the script.

```text
WHP_R/
  WHP.zip
  WHPR_IPS.zip
  WHPR_Patcher.py
  OUT/
    whpdm.zip
    neogeo.xml
    WHPR.neo
```

Run the same patch operation from a terminal in the installation folder.

```sh
python WHPR_Patcher.py --apply WHP.zip
```

Keep `OUT/whpdm.zip` and `OUT/neogeo.xml` together for [MAME](../README.md#mame). Supply your own BIOS. For a [NEO container](../README.md#neosd--geolith--mister), use `OUT/WHPR.neo`.

## MiSTer SCB1 v2 test patch

Run the full IPS kit first to create `OUT/WHPR.neo`. Keep `WHPR_Raster_Patcher.py` and `WHPR_Raster_MiSTer.ips` together beside the kit. The command creates a new NEO file for a MiSTer run.

```sh
python WHPR_Raster_Patcher.py OUT/WHPR.neo OUT/WHPR_Raster_SCB1_v2.neo
```

| File | SHA-256 |
|---|---|
| `OUT/WHPR.neo` from the title-reveal kit | `82745505375928419d6ed211a8f50d26b07090869999b8add2f2656e9626eca5` |
| `WHPR_Raster_MiSTer.ips` | `752e4859553bceab45f33c33dba6e01f0620cd110b0052213bfda22cfdbceffb` |
| `OUT/WHPR_Raster_SCB1_v2.neo` | `524e783a8bef748f0fb6909051fbc26241826bc01907503c0b7504228d99f4dd` |

The test delta targets the NEO container. For the standard MAME build, use the ZIP and XML produced by the full kit.

The candidate was tested on all eight Death Match arenas under MAME 0.276 in AES mode. MiSTer loader conversion and SDRAM addressing passed the RTL bench. Use 128 MiB SDRAM on a single-module MiSTer. Physical qualification is pending. The simulated FX68K returned after 792 cycles in one SCB1 case against a 768-cycle line budget. The MVS reference run under MAME still showed a floor offset of up to 44 px in the saw arena.

## Troubleshooting

| Message or condition | Resolution |
|---|---|
| `WHPR_IPS.zip not found beside the script` | Copy the full bundle to the script directory with that exact filename. |
| `expected one source CRC` | Use an original World Heroes Perfect ROM ZIP whose components match the [stock checksums](../README.md#ips-source-and-target-structure). |
| `IPS bundle integrity failure` | Download the complete kit again and check its [SHA-256](../docs/RELEASE_RESTORATION.md#title-reveal-release). |
| `Release: previous restored release.` | The patcher identified a historical kit. Download the current `WHPR_IPS.zip` for the title reveal. |
| `WHPR_IPS.ips does not match this release` | This message applies to the [original historical kit](../docs/RELEASE_RESTORATION.md#previous-restored-release). Move the old external IPS aside to use the built-in P1 restoration. |
| `OUT already contains a release file` | Move or rename the previous `OUT` before running the patcher again. |
| `Cannot write OUT or read input` | Move the inputs and patcher to a writable user directory such as Documents. |
| `Source WHPR.neo SHA-256 mismatch` | Generate `WHPR.neo` with the title-reveal kit and use that output as the raster patch input. |

See the [patcher validation](../docs/PATCHER_VALIDATION.md) for the verification results.

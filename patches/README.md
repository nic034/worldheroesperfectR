# WHPR IPS Patcher

Use `WHPR_IPS.zip` and the included `WHPR_Patcher.py` with your original `WHP.zip`. The playtest kit installs the animated title reveal, SCB1 v2 and the NeoSD playtest fixes in one pass for MAME and NEO.

## Files in this directory

| File | Purpose |
|---|---|
| [WHPR_IPS.zip](WHPR_IPS.zip) | Complete kit with both IPS stages, release manifest, patcher, MAME software list and `README.txt` |
| [WHPR_Patcher.py](WHPR_Patcher.py) | Python GUI and CLI patcher. Use it with the complete ZIP alongside it. |
| [neogeo.xml](neogeo.xml) | MAME software list for this release. The patcher writes the matching copy to `OUT`. |
| `README.md` | This installation and troubleshooting guide |

The patcher reads `base.zip` (19 IPS files), `final.zip` (16 IPS files) and `release.json` directly from `WHPR_IPS.zip`. The P1 and P2 deltas are `whpr-p1.p1.ips` and `whpr-p2.p2.ips` inside `final.zip`. Both are applied automatically, including SCB1 v2 and the playtest fixes. Use the complete ZIP as downloaded. [Release checksums](../docs/RELEASE_RESTORATION.md#neosd-playtest-build).

P1 remains 2 MiB, the same size as the stock file. The patcher adds a separate 7 MiB P2 with seven switchable 1 MiB banks. [Program memory map](../README.md#rom-architecture).

## Installation

1. Install Python 3.9 or later. The graphical interface requires Tkinter.
2. Keep [`WHPR_IPS.zip`](WHPR_IPS.zip) in a writable folder and extract only `WHPR_Patcher.py` alongside it. Place your original `WHP.zip` there or select it from another folder.
3. Open `WHPR_Patcher.py`, select the original `WHP.zip` with **Browse** and click **PATCH & VERIFY ROM**.
4. Check for `Release: NeoSD playtest build.` followed by PASS. The verified files appear in `OUT` next to the script.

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

## SCB1 v2 validation

The playtest kit generates the matching MAME set and NEO. See the [NeoSD playtest results](../docs/RELEASE_RESTORATION.md#neosd-playtest-build) for the new checks and current NEO hash.

The preceding SCB1 v2 release was tested on all eight Death Match arenas under MAME 0.276 in AES mode. MiSTer loader conversion and SDRAM addressing passed the RTL bench. Use 128 MiB SDRAM on a single-module MiSTer. Physical qualification is pending. The simulated FX68K returned after 792 cycles in one SCB1 case against a 768-cycle line budget. The MVS reference run under MAME still showed a floor offset of up to 44 px in the saw arena.

## Troubleshooting

| Message or condition | Resolution |
|---|---|
| `WHPR_IPS.zip not found beside the script` | Copy the full bundle to the script directory with that exact filename. |
| `expected one source CRC` | Use an original World Heroes Perfect ROM ZIP whose components match the [stock checksums](../README.md#ips-source-and-target-structure). |
| `IPS bundle integrity failure` | Download the complete kit again and check its [SHA-256](../docs/RELEASE_RESTORATION.md#neosd-playtest-build). |
| `Release: previous restored release.` | The patcher identified a historical kit. Extract the patcher bundled in the current `WHPR_IPS.zip`. |
| `WHPR_IPS.ips does not match this release` | This message applies to the [original historical kit](../docs/RELEASE_RESTORATION.md#previous-restored-release). Move the old external IPS aside to use the built-in P1 restoration. |
| `OUT already contains a release file` | Move or rename the previous `OUT` before running the patcher again. |
| `Cannot write OUT or read input` | Move the inputs and patcher to a writable user directory such as Documents. |

See the [patcher validation](../docs/PATCHER_VALIDATION.md) for the verification results.

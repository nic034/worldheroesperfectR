# WHPR IPS Patcher

Use the complete kit with your original `WHP.zip` to install the animated title reveal.

## Files in this directory

| File | Purpose |
|---|---|
| [WHPR_IPS.zip](WHPR_IPS.zip) | Complete kit with both IPS stages, release manifest, patcher, MAME software list and `README.txt` |
| [WHPR_Patcher.py](WHPR_Patcher.py) | Python GUI and CLI patcher. Use it with the complete ZIP alongside it. |
| [neogeo.xml](neogeo.xml) | MAME software list for this release. The patcher writes the matching copy to `OUT`. |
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

See the [patcher validation](../docs/PATCHER_VALIDATION.md) for the verification results.

# WHPR IPS Patcher

## Files in this directory

| File | Purpose |
|---|---|
| [WHPR_IPS.zip](WHPR_IPS.zip) | Complete kit with the title-reveal IPS stages, Python patcher, MAME XML and installation instructions |
| [WHPR_Patcher.py](WHPR_Patcher.py) | Standalone Python GUI and CLI patcher |
| [neogeo.xml](neogeo.xml) | MAME software list for the corrected release |

The kit contains `base.zip`, `final.zip` and `release.json` for patching, plus `WHPR_Patcher.py`, `neogeo.xml` and `README.txt`. Both stages together produce the title-reveal release from your original `WHP.zip`. The two program IPS files are inside `final.zip` and are applied automatically.

## Installation

1. Install Python 3.9 or later. The graphical interface requires Tkinter.
2. Download [`WHPR_IPS.zip`](WHPR_IPS.zip) and extract `WHPR_Patcher.py` beside the ZIP in a writable folder. Keep the original ZIP filename and leave `base.zip`, `final.zip` and `release.json` inside it.
3. Run `WHPR_Patcher.py`, select your original `WHP.zip` with **Browse** and click **PATCH & VERIFY ROM**. The CLI accepts the same input.
4. After PASS, open `OUT` beside the script to find `whpdm.zip`, `neogeo.xml` and `WHPR.neo`.

```sh
python WHPR_Patcher.py --apply /path/to/WHP.zip
```

| Message or condition | Resolution |
|---|---|
| `WHPR_IPS.zip not found beside the script` | Copy the full bundle to the script directory with that exact filename. |
| `Release: previous restored release.` | The patcher recognized a historical kit. Use the current `WHPR_IPS.zip` to install the title reveal. |
| `WHPR_IPS.ips does not match this release` | On the original historical bundle, remove the external IPS to use the patcher's built-in P1 restoration. |
| `OUT already contains a release file` | Move the previous output files before running the patcher again. |
| `Cannot write OUT or read input` | Move the inputs and patcher to a writable user directory such as Documents. |

See the [main README](../README.md) for the source and target ROM maps and [release restoration](../docs/RELEASE_RESTORATION.md) for the corrections, checksums and test scope.

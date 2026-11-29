# WHPR IPS Patcher

## Files in this directory

| File | Purpose |
|---|---|
| [WHPR_IPS.zip](WHPR_IPS.zip) | Complete kit with the corrected IPS stages, Python patcher, MAME XML, optional P1 update and installation instructions |
| [WHPR_Patcher.py](WHPR_Patcher.py) | Standalone Python GUI and CLI patcher |
| [neogeo.xml](neogeo.xml) | MAME software list for the corrected release |
| [WHPR_IPS.ips](WHPR_IPS.ips) | Optional 31-byte correction to the `whpr-p1.p1` produced by the original full bundle |

The kit contains `base.zip`, `final.zip` and `release.json` for patching, plus `WHPR_Patcher.py`, `neogeo.xml`, `WHPR_IPS.ips` and `README.txt`. Both IPS stages together produce the corrected release. The standalone `WHPR_IPS.ips` applies to the older bundle's P1 with CRC32 `c238e2cf`. Supply your own original `WHP.zip`.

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
| `WHPR_IPS.ips does not match this release` | Redownload `WHPR_IPS.ips` from the link above or remove the file to use the identical built-in copy. The patcher checks the external IPS when the original bundle requires the P1 update. |
| `OUT already contains a release file` | Move the previous output files before running the patcher again. |
| `Cannot write OUT or read input` | Move the inputs and patcher to a writable user directory such as Documents. |

See the [main README](../README.md) for the source and target ROM maps and [release restoration](../docs/RELEASE_RESTORATION.md) for the corrections, checksums and test scope.

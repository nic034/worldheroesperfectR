# WHPR IPS Patcher

## Files in this directory

| File | Purpose |
|---|---|
| [WHPR_Patcher.py](WHPR_Patcher.py) | Standalone Python GUI and CLI patcher |
| [neogeo.xml](neogeo.xml) | MAME software list for the corrected release |
| [WHPR_IPS.ips](WHPR_IPS.ips) | Optional 31-byte correction to the `whpr-p1.p1` produced by the original full bundle |

Stock-ROM installation requires the full `WHPR_IPS.zip` archive, distributed separately. `WHPR_IPS.ips` applies to the preceding release's P1 with CRC32 `c238e2cf`.

## Installation

1. Install Python 3.9 or later. The graphical interface requires Tkinter.
2. Put `WHPR_Patcher.py` and the separately obtained `WHPR_IPS.zip` in the same writable folder. Place `WHPR_IPS.ips` in that folder if you want to use the separate P1 update.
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

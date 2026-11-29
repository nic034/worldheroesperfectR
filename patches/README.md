# WHPR IPS Patcher

## Files in this directory

| File | Purpose |
|---|---|
| [WHPR_Patcher.py](WHPR_Patcher.py) | Standalone Python GUI and CLI patcher |
| [neogeo.xml](neogeo.xml) | MAME software list for the corrected release |
| [WHPR_Update.ips](WHPR_Update.ips) | Targeted 31-byte P1 correction; automatically included by the current patcher when needed |

The full **WHPR_IPS.zip** archive is distributed separately and is intentionally not included in this directory. The small update IPS alone cannot reconstruct WHPR from the original game.

## Installation

1. Install Python 3.9+ with Tkinter.
2. Place WHPR_Patcher.py, the separately obtained WHPR_IPS.zip and your original WHP.zip in the same writable folder.
3. Run WHPR_Patcher.py and click **PATCH & VERIFY ROM**.
4. The verified outputs are created in OUT beside the script: whpdm.zip, neogeo.xml and WHPR.neo.

The current patcher accepts the previous full bundle and automatically restores the seven P1 corrections, or accepts the corrected bundle without applying the update twice. Existing outputs are never overwritten and administrator privileges are not normally required.

CLI: `python WHPR_Patcher.py --apply /path/to/WHP.zip`.

See the [main README](../README.md) for the source and target ROM maps and [release restoration](../docs/RELEASE_RESTORATION.md) for the corrections, checksums and test scope.

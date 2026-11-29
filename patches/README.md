# WHPR IPS Patcher

Download [WHPR_Patcher.py](WHPR_Patcher.py) and [WHPR_IPS.zip](WHPR_IPS.zip), put beside original WHP.zip in a writable directory, install Python 3.9+ with Tkinter, and click **PATCH & VERIFY ROM**. OUT beside the script contains whpdm.zip, neogeo.xml and WHPR.neo. Existing outputs are refused. No automatic UAC elevation.

CLI: `python WHPR_Patcher.py --apply /path/to/WHP.zip`.

The current patcher supports the hosted original archive with an automatic embedded 31-byte P1 correction, or the rebuilt corrected archive without an additional overlay. [WHPR_Update.ips](WHPR_Update.ips) is the same correction for the exact previous P1 only; no manual application is needed when using the patcher.

To rebuild the corrected bundle, extract base.zip from the hosted WHPR_IPS.zip and run `python ../tools/build/create_stock_bundle.py base.zip neogeo.xml WHPR_IPS_new.zip`. ZIP metadata can differ; output ROM identities must match.

See [main README](../README.md) for the stock/target ROM tables and [release restoration](../docs/RELEASE_RESTORATION.md) for hashes and test scope.

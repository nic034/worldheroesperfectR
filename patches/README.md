# WHPR IPS Patcher

## Apply the full release bundle

Place **WHPR_Patcher.py**, **WHPR_IPS.zip** and your original **WHP.zip** in a writable user folder. The expected bundle path in the repository checkout is `patches/WHPR_IPS.zip`. The full IPS bundle is supplied separately; it has not been uploaded to this repository.

Install Python 3.9+ with Tkinter, double-click WHPR_Patcher.py, select WHP.zip, and press **PATCH & VERIFY ROM**. WHP.zip is never modified. On success, OUT beside the script contains whpdm.zip, neogeo.xml and WHPR.neo (85,331,968 bytes). Existing files are refused. The output location is fixed in both GUI and CLI.

```sh
python WHPR_Patcher.py --apply /path/to/WHP.zip
```

No administrator access is normally required. A permission failure is reported and the user should move the tool and archives to a writable folder such as Documents. The script does not elevate itself or disable Windows UAC.

## Private bundle

The new full WHPR_IPS.zip contains two internal patch stages and integrity metadata. The first stage uses the previous stock-base IPS archive from WHPR_Patcher_Kit_Ryoko.zip; the second applies the final program adjustments, P1 layout, C padding, and both-player MODE SELECT fix. Users do not select a WHPR intermediate archive.

- Stock-base IPS archive SHA-256: `073e06cef9055be58427e12468ebf06a8b6e27af064a5235316ada67148d1cf6`.
- Delivered full private bundle SHA-256: `373c9566272a2957ae13693fd3ea3290ff608e0c487354943dee01f1a72180ca`.
- Expected NEO SHA-256: `d652bf829dcc2e1f0be6058e6b36df7b5b6d355cd210e8d5d3d218683c448514`.

To regenerate a private pack, extract the older base IPS ZIP from the separately supplied kit, name it WHPR_Base_IPS.zip, and run from the patches directory:

```sh
python ../tools/build/create_stock_bundle.py WHPR_Base_IPS.zip neogeo.xml WHPR_IPS.zip
```

ZIP metadata may differ when regenerated. Do not publish the private bundle or original dumps. The obsolete public migration archive is retained only in Git history.

## Qualification

The final stage was applied to all 24 verified base-stage outputs and compared against the final delivered ROM set: 24/24 identical components, identical XML, and byte-identical NEO. Eleven automated tests passed, including full-pipeline fixture, wrong source, malformed IPS, XML region/size/offset, corrupt bundle, overwrite prevention, and simulated permission denial. The original fixture test was subsequently repeated successfully with the genuine stock archive supplied by the owner. Actual Windows UAC and final Geolith/hardware runs are pending. See [main README](../README.md).

## Genuine stock input verification

The exact owner-supplied stock WHP.zip (SHA-256 `31bb8485e4827cfb2f8cef37408fb2ddfa81e3241d30358020affa3be0d419d2`) has now been tested from a different working directory. All 24 intermediate and 24 final components passed verification, all final ROM members and XML match the release byte for byte, the generated NEO SHA-256 is `d652bf829dcc2e1f0be6058e6b36df7b5b6d355cd210e8d5d3d218683c448514`, and MAME 0.276 reports the software set is good. Native Windows UAC remains untested.

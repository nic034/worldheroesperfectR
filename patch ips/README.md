# WHP R — Normalized IPS patcher

## Apply the patch

1. Download [WHPR_IPS_normalized.zip](WHPR_IPS_normalized.zip) and [whpr_patcher.py](whpr_patcher.py) to the same folder. Keep the patch ZIP intact.
2. Install Python 3.9+ with Tkinter (standard Windows installer; Linux may need python3-tk).
3. Double-click whpr_patcher.py or run `python whpr_patcher.py`. Select the exact compiled WHP R source ZIP, the IPS bundle and a fresh output folder.
4. Click **PATCH & VERIFY ROM**. A successful run displays `PASS: 24/24 ROM components verified`.
5. Use the generated `whpdm.zip` and `neogeo.xml` with the [main README](../README.md) instructions. The source ZIP is never modified.

CLI:
```sh
python whpr_patcher.py --apply /path/to/source/whpdm.zip WHPR_IPS_normalized.zip /path/to/output
```

## Source and integrity

The public pack migrates the exact compiled WHP R source revision identified by ZIP SHA-256 `b801cdb6532dfdb288198789feb647f8d85bc59196d20fcd676edcdeb96c1f4b`. It is not a patch for stock commercial WHP. A different revision or repacked ZIP is rejected. Owners of other builds can use the normalizer instead.

Patch ZIP SHA-256: `5da0310ebe25908f630216b459a2c9cd2c1119f56720c4787456894f1f3e62c1`.

The archive contains 14 standard IPS extension records, a 24-component manifest, a source-slice recipe, the MAME software list and an empty base. It distributes no original game ROM bytes. The supplied patcher is required to assemble the source slices before applying IPS; standalone IPS utilities alone are insufficient.

Reconstruction was verified against all 24 normalized ROM components and the matching XML. The MAME 0.276 audit passed. Physical hardware and native Windows GUI operation are not certified by this CLI test.

Regenerate the public pack (choose a new output filename):
```sh
python ../tools/build/make_public_ips.py neogeo.xml WHPR_IPS_normalized_new.zip
```

To normalize a different verified personal build, use `tools/build/normalize_whpr.py`. `tools/build/mk_normalized_ips.py` can generate a local patch bundle from both source and target; keep bundles containing game data private.

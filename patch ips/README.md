# WHP R ROM Patcher

Standalone Python 3.9+ application for AES/MVS ROM reconstruction. Tkinter is included in the standard Windows Python installer (on Linux install python3-tk if needed).

## Quick start

1. Place `whpr_patcher.py` beside the separately supplied `WHPR_IPS.zip`.
2. Double-click the script or run `python whpr_patcher.py`.
3. Select the matching original, unmodified WHP archive. Select a fresh output directory.
4. Click **PATCH & VERIFY ROM**.
5. Use the generated `whpdm.zip` and `neogeo.xml` with MAME and your own BIOS.

The application applies IPS literal/RLE records and truncation, finds source components by CRC32, verifies the output size, CRC32 and SHA-1, checks manifest/XML consistency and validates the resulting ZIP. No original ROM is modified. Existing output files are refused.

CLI: `python whpr_patcher.py --apply ORIGINAL.zip WHPR_IPS.zip OUTPUT_DIR`.

## Current patch bundle

19 patches, 24 reconstructed components. The pack corresponds to the Deathmatch corner-deadlock fix and MVS round-duration hardening.

- Patch ZIP SHA-256: `d5be29739feb6cb3cbfca1939ab79ad18cd7fa945dfe01092e527defd14941f6`.
- Reference compiled ROM ZIP SHA-256: `8af9336d35d617e6d21ac162317206b4d0fe3ac6a0c7429c2f0572c7c4768260`.
- ZIP metadata can differ on reconstruction; all 24 decompressed components must match exactly.
- Validation of this pack: CLI reconstruction, 24/24 byte-identical components, MAME 0.276 software audit PASS. Previous GUI version was also exercised under Xvfb with wrong-source and existing-output rejection.
- Native Windows GUI execution and physical AES/MVS gameplay are not part of this patcher test.

## Regenerate locally

The canonical generator is [tools/build/mkips.py](../tools/build/mkips.py). Generate from your original archive and a verified current compiled build, then ZIP the generated IPS, manifest, software list and empty source file at the archive root:

```sh
python3 tools/build/mkips.py creer /path/whp.zip build/whpdm.zip ips-new
python3 -m zipfile -c WHPR_IPS.zip ips-new/*.ips ips-new/manifeste.json ips-new/neogeo.xml ips-new/vide.bin
```

The generator retains the historical manifest field names for compatibility. The GUI is English. The old binary IPS directory contents are removed from main to prevent accidental use of mismatched revisions; they remain in Git history. The refreshed pack and compiled ROM are local deliverables, not committed binaries.

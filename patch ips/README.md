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

19 patches, 24 reconstructed components. The pack corresponds to the Deathmatch corner-deadlock fix, MVS round-duration hardening and Jack dash LK, Captain Kidd hop, Hanzou grounded ABC, Muscle Power Lariat and NEO-DIO aerial HK recovery fixes, and the provisional Ryoko recovery adjustment.

- Patch ZIP SHA-256: `e61a496946f733af87e4685f433173e786152aec658fc6214fd8f8f67863175d`.
- Reference compiled ROM ZIP SHA-256: `eed534050114d972df838ac982aa46bb1fa00f4e86fcd3f2ce51f0fa1f471bc3`.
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

## Normalized ROM export (review candidate)

Generate a portable 24-component MAME set and TerraOnion NEO container after building the original sparse set. This is a lossless layout migration, not a gameplay patch.

```sh
python3 tools/build/normalize_whpr.py build/whpdm.zip build/neogeo.xml normalized
python3 tools/build/mk_normalized_ips.py build/whpdm.zip normalized/whpdm.zip normalized/neogeo.xml WHPR_IPS_normalization.zip
python3 "patch ips/whpr_patcher.py" --apply build/whpdm.zip WHPR_IPS_normalization.zip rebuilt
```

Keep the sparse build and its XML as inputs to the existing build tools. The normalized XML is generated for each build; do not substitute a different revision's hashes. C1–C16 are 4 MiB each, paired and interleaved across 64 MiB, preserving all existing tile addresses. P1 is reordered into linear chip order with MAME word swap; P2 stays 7 MiB, giving 9 MiB of total program data. Fixed ROM is 128 KiB; M and V are unchanged. The normalized output is intended for explicit qualification on Geolith, NeoSD and MiSTer, not certified on these targets.

The migration IPS ZIP is local-only and uses the exact preceding WHPDM ZIP as the source, not stock WHP. A stock-source pack can be generated using the same generator with a verified original WHP ZIP, but must be separately qualified. See [normalization validation](../docs/NORMALIZATION_VALIDATION_2026-11-29.md).


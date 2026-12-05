# Compact release startup logo qualification

## Scope and pinned artifact

The merge at `3fba95d6aa4425f7be8846f40912f336fb76740c` publishes the 8 MiB compact PROM. The following SHA-256 values identify the ROM payload independently of later documentation-only commits.

| File | SHA-256 |
|---|---|
| WHPR_IPS.zip | `7baebba3aeb8a85c34718fc87467611433608833f35e209d3037a46bdbf33cc9` |
| WHPR.neo | `36dd8f6951c0624f9675b764256e33a295831492c3a8294f20637a46fc0ed2f2` |

The compact builder copies the first 1 MiB of the old P2 unchanged and replaces the Death Match banks that follow it. The title code and palettes reside in selector 1, and its C-ROM data is retained. The historical MAME title test does not qualify the current image on MiSTer hardware.

The runner also accepts the [stage banking candidate](PATCHER_VALIDATION.md#death-match-stage-banking). Use the SHA-256 recorded for the revision being compared.

## Repeatable automated bench

Run from the repository root with Python 3.9 or later.

```sh
python tools/mame/test_release_logo.py --output logo-artifact-audit
python tools/mame/test_release_logo.py --stock /path/WHP.zip --bios-dir /path/bios --output logo-runtime
```

The second command requires MAME (the baseline is 0.276), the authentic original WHP archive and user-supplied Neo Geo BIOS archives. Use a new output directory per run. It reconstructs the exact NEO, checks all 24 components and verifies the optional Darksoft and BackBit exports. Separate MAME AES/UniBIOS 4.0 and MVS/Europe runs test the fixed and seven switchable program windows, two attract-mode title appearances, reveal/highlight/settled frames, SCB1/2/3/4 values and cleanup, then real input transitions to NORMAL and Death Match. The bench preserves logs and PNGs and reports failures in results.json. The artifact-only run does not execute the game.

## MiSTer core and hardware analysis

Use the reconstructed WHPR.neo only after matching the SHA-256 above. Record the NeoGeo core build/commit, MiSTer firmware version, SDRAM capacity and module configuration, AES/MVS mode, BIOS, video settings and whether this is a cold power-on or a warm reset. A single SDRAM module requires 128 MiB for this layout. Do not treat the older 9 MiB version or a converted set as the compact image.

1. Cold boot in AES and MVS and record the full attract cycle twice, without skipping the title. Capture native unfiltered video, including reveal, fully visible logo and highlight.
2. Start a NORMAL and a Death Match game from the title, then reset from each and observe the next title. Verify the logo clears when entering combat.
3. Compare captures with the MAME title_0.png (settled), title_1.png (highlight), title_2.png (reveal). Align the visible area and phase; scaling, CRT effects and RGB conversion can differ. Keep the original frames.
4. If the logo is missing, collect an RTL trace with the same core revision: P bank selector writes at 0x2FFFF0; selector 1 reads in the 0x200000–0x2FFFFF CPU window; sprite slots 355–374, their SCB1 attributes and SCB2/3/4; palette banks F8/F9/FA; C-ROM tile fetches 0x18000–0x18117 and both data lanes. Compare with the MAME probe. A missing selector, wrong tile bytes or correct sprite data with absent rendered pixels point to different failure paths.
5. For a regression comparison, record the older affected image's hash and run it using exactly the same core, BIOS and video settings.

### Matched-frame analysis

Install Pillow 9.1 or later. Name the phase-matched MiSTer captures title_0.png, title_1.png and title_2.png. Determine the same logo-only rectangle in each coordinate system, excluding credits and unrelated text. Supply actual crop coordinates and core revision.

```sh
python tools/mame/compare_mister_logo.py --neo logo-runtime/rom/WHPR.neo --mame-dir logo-runtime/aes-title --mister-dir mister-captures --mame-crop LEFT,TOP,RIGHT,BOTTOM --mister-crop LEFT,TOP,RIGHT,BOTTOM --core CORE_REVISION --bios unibios40 --sdram 128MiB --system aes --output logo-comparison
```

The comparator produces aligned logo crops, RGB difference images and luminance correlation/contrast metrics. Its provisional thresholds are diagnostic, not hardware acceptance limits. Even matching images cannot establish full startup, reset or transition coverage.

A loader-only or ROM hash check cannot establish rendered title visibility. Mark MiSTer PASS only after the actual startup/transition captures or equivalent full video-path RTL execution demonstrate the expected logo. Keep the core revision and evidence with the result.

## Status

The published ZIP was independently retrieved on 5 December 2026: its SHA-256 matched the pinned value, outer and inner ZIP member CRCs passed, both 24-component manifests were readable, all 19 base and 16 final IPS entries matched declared sizes and IPS headers, and the standalone patcher and both XML copies matched the packaged versions byte for byte. The full stock reconstruction and new runtime runner were not executed in this environment.

The compact kit identity is documented in [PATCHER_VALIDATION.md](PATCHER_VALIDATION.md#backbit-platinum-mvs). The new automated runner is provided for execution with the required ROMs and emulator. No fresh MAME or physical MiSTer results are claimed by this document. The previously reported missing logo remains open pending this qualification.

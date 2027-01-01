# R18 — independently qualified bounded CPU recovery (January 1, 2027)

Compared against released main `6104d34c725ea98b2dd17e9dd7c4054a50262ba4`, C32 SHA-256 `19548b9bc07b9da67bca11ecd3754cefdcdb517c72610e7943c938a8e06fa93f`. MAME 0.276; owner-provided originals and BIOS. This is a targeted program correction, not a new from-scratch game build. No ROM, BIOS, graphics, or sound assets are committed.

## Accepted: CPU gets up before countdown ends (original issue 5)

118 changed program bytes (68 P1, 50 P2). Install only the bounded fixed-P1 recovery helper and matching five Death Match bank-local hooks. Existing human input, countdown and third-fall termination remain. No sprite, IRQ timer, VBlank, C32 relocation, title, graphics or sound data changes.

The accelerated directed KO fixture reproduces failure (one fall => loss) on AES JP and MVS Euro. With the candidate both profiles recover twice, at life 0x3C and 0x1E, then end on the third fall and reach the next match; both human idle and button-mash controls have identical timings and outcomes (eight runs total). The fixture temporarily sets ladder progress to 15 for deterministic probability coverage. It is not a measurement of natural CPU recovery probabilities or full campaign completion.

| Stage/profile | Missed frames, before/after | Skipped raster, before/after | Max floor | Peak ACK→write cycles |
|---|---:|---:|---:|---:|
| 16 AES JP | 7/7 | 71/71 | 5 px | 1022 |
| 16 MVS EUR | 71/71 | 163/163 | 5 px | 1022 |
| 19 AES JP | 7/7 | 29/29 | 6 px | 1022 |
| 19 MVS EUR | 8/8 | 14/14 | 6 px | 1042 |
| 1C AES JP (auxiliary) | 32/32 | 188/188 | 0 px | 646 |
| 1C MVS EUR (auxiliary) | 28/28 | 185/185 | 0 px | 646 |

Each combat replay covers 1198 complete cadence frames, no doubles, no missing video ACK, equivalent compressed gameplay and unchanged measured geometry/coverage/latency. Three of the four stage16/19 comparisons have byte-identical raw traces. For MVS stage16 a first MAME launch failed on a missing IN5 port; a new zero-offset replay passed. Some raw MVS16 and MVS1C IRQ PCs/offsets differ; the measured totals/peaks and gameplay remain equal. Do not equate this with pixel-for-pixel whole-game identity. In 1C combat, raster observer covers only 1196/1197 frames of 1198 on both sides; no strict full-coverage PASS is claimed for that combat observation. Four separate 1021-frame 1C directed pans (AES/MVS Standard/Turbo) independently pass the full matrix: peak floor 0 px, no bad resume, identical coverage, peak IRQ latency 488/646/488/586 cycles unchanged. The isolated `cpu_recovery_release_gate.py` passes 4 ordinary Death Match combat comparisons, 8 recovery controls and 4 pans. Historical strict performance target of 2 MVS16 missed updates remains open; this is not a timing optimization or a replacement for that gate.

## Other seven-item workstream disposition

- Ring 0x17: broad and narrow classifier trials 12→7 px AES Standard, but unmeasured samples 224→253 and skipped 50→55. Broad MVS Turbo also 334→335 unmeasured. Reject both. MVS special combat broad trial timed out; no full qualification.
- Jungle 0x18: combined two edits 9→7 px AES Standard; AES Turbo 9→8 px but coverage gaps 83→85. Isolating the fresh-address range restores Turbo coverage to 83 but leaves 9 px peak. Reject both.
- Metal Mesh 0x1C scroll/seam: isolated bank-local dirty flag succeeds in the directed 1099-frame geometry test. Phase errors 993→0, all 320 columns covered, continuous X changes 419/379/298 in three windows, unchanged vertical changes. Pan/cadence matrix not completed (one emulator memory-pressure termination); no release. Physical exact seam remains unqualified.
- Electrical cue: Dragon P1/Hanzou P2 directed replay dispatch of 04 falls 6→0 with A3/AA 20/20 retained, reaction 296 unchanged. Swapping the fighters preserves 296/148 reaction counts and removes 6 malformed dispatches, but A3 dispatch 14→15. Existing exact cue-count gate fails (extra cue not independently reconciled). Jack test insufficient reaction coverage. Reject for release pending independent cue-event match and listening test; no audio assets changed.
- Stage16 sprite transfer/SCB1: read-only audit 1198 frames, 57,822 reconciled PC/region records. Median SCB1 data writes 482 updated vs 590 missed; address writes 65 vs 116; SCB3 101 vs 61. This is association, not exact CPU cost. No new optimization accepted.
- Stage16 VBlank/missed raster: 71 missed, 0 doubles, 24 service-to-wait intervals cross VBlank; 1127 updates and 1198 native counter writes. Of the 71 missed intervals, 25 long with bus, 23 long without bus, 23 shorter with bus. No timing fix accepted. R1 saw-HUD remains rejected.

## Patcher and release

Both stock A/B inputs complete 48/48 checks, 24 identical final components; standard and C32 NEO match independently modified images exactly. BackBit/Darksoft outputs match between A/B (six components each). MAME software audits pass for base C32, candidate C32 and candidate standard. Base IPS and C32 overlay are untouched. Independent `repack_cpu_recovery.py` reproduces the exact refreshed kit. 264 build unit tests (2 skipped) and 456 MAME harness tests pass, including the new source guard and recovery result checks. Full GNU 68k from-source assembly/build and physical hardware test were not run in this environment; source build checks the bank addresses and helper encoding. The distributed binary is the verified A/B stock-IPS reconstruction.

Standard SHA-256 `f00f9c1cf973ffdb5304abac2b4908763909a0b97201b15aa772c07dcf1a8490`; C32 `d9b06588724d0aed6d3e413506c8f61c11972648f4f6cf311eab4d42df6c317b`; kit `b780f71a8419a084bbd6d7870e7082cbc853a115174c6a66f26c8d440fa5e7a8`. [Numeric evidence](evidence/WHPR_FIELD_R18_2027-01-01.json).

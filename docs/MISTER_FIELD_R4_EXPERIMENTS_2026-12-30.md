# R4 — Saw/Oil IRQ experiments, 2026-12-30

**Not a release. All new P-ROM experiments quarantined. No official IPS, merge or C32 release.**
Base main: `87fe3c031daaf4ef8c251becf054a0ba283ff340` (confirmed against GitHub).
R3 private candidate SHA256: `22ab2366974ca4577b0764af697a409c05d57e59413327c276288a70d82f73dc`.
The R3 tracker remains authoritative for all 15 reported items; this round addresses only
the two outstanding cadence/floor paths. No additional item is closed. Prior R3 changes are
retained locally, not publicly merged. No complete gameplay campaign or physical-hardware
validation was performed this round.

## Method

MAME 0.276, owner-supplied local R3 C32 and BIOS. Each special replay measures 1,198
video frames. JP AES Standard is the field report's profile, but the neutral two-player
replay is not the exact solo CPU reproduction. EUR MVS is a separate stress/control profile.
Never confuse its 71 missed updates with the JP AES baseline of 8. A missed update means
a video frame with zero game updates, not necessarily a perceptible full frame freeze.
All meter comparisons keep floor raster coverage and interrupted VRAM write safety.
No game media or original ROM files in this archive.

## Experimental results

Each listed candidate is derived from the exact same R3 image.
FastA/C/AC and D shorten the stage-scoped interrupted-PC classifier, without changing
the pair raster timer (0x0301); maskT changes mask tests in the native loop, maskD
combines that with fastD. Group3/4 sample groups of three/four lines (0x0482/0x0603).
SCB3g2/g4 additionally recognize the precise SCB3 resume positions using saved D0.
None is qualified for a production patch. Group4 saw required a +60 replay boot offset;
that is not a phase-matched comparison. The improved observer measures all rows
represented by each experimental group. All measured missed updates are raw counters.

| Candidate/run | Profile | Stage | Missed frames /1198 | Floor peak px | Frames >8px | Attempt |
|---|---|---|---:|---:|---:|---|
| special-snd | neogeo:euro | 16 | 71 | 5 | 0 | 0 |
| special-snd | neogeo:euro | 19 | 8 | 6 | 0 | 0 |
| special-snd | neogeo:euro | 1a | 0 | 1 | 0 | 0 |
| snd-jp-special | aes:japan | 16 | 8 | 5 | 0 | 0 |
| snd-jp-special | aes:japan | 19 | 7 | 6 | 0 | 0 |
| fastD-special | neogeo:euro | 16 | 61 | 5 | 0 | 0 |
| fastD-special | aes:japan | 16 | 7 | 5 | 0 | 0 |
| fastD-oil | neogeo:euro | 19 | 8 | 4 | 0 | 0 |
| fastD-oil | aes:japan | 19 | 6 | 4 | 0 | 0 |
| fastA-saw | neogeo:euro | 16 | 68 | 5 | 0 | 0 |
| fastC-saw | neogeo:euro | 16 | 66 | 5 | 0 | 0 |
| fastAC-saw | neogeo:euro | 16 | 77 | 5 | 0 | 0 |
| maskT-special | neogeo:euro | 16 | 67 | 5 | 0 | 0 |
| maskD-special | neogeo:euro | 16 | 58 | 5 | 0 | 0 |
| group3-special | neogeo:euro | 16 | 8 | 13 | 33 | 0 |
| group3-special | neogeo:euro | 19 | 3 | 9 | 1 | 0 |
| group4-special | neogeo:euro | 16 | 2 | 9 | 50 | 60 |
| group4-special | neogeo:euro | 19 | 2 | 7 | 0 | 0 |
| scb3g2-special | neogeo:euro | 16 | 111 | 5 | 0 | 0 |
| scb3g2-special | neogeo:euro | 19 | 11 | 6 | 0 | 0 |
| scb3g2-special | aes:japan | 16 | 11 | 5 | 0 | 0 |
| scb3g2-special | aes:japan | 19 | 8 | 5 | 0 | 0 |
| scb3g4-special | neogeo:euro | 16 | 2 | 9 | 7 | 0 |
| scb3g4-special | neogeo:euro | 19 | 2 | 7 | 0 | 0 |
| scb3g4-special | aes:japan | 16 | 0 | 8 | 0 | 0 |
| scb3g4-special | aes:japan | 19 | 3 | 7 | 0 | 0 |

The 4-row variant is much faster, but fails floor fidelity; with more precise SCB3 classification,
JP saw hits zero missed updates but worsens 5→8 px, MVS saw still has seven frames above 8 px
and ACK-to-floor-write peak reaches 1,090 cycles. The two-row SCB3 variant is slower.
The native SCB3 write sequences explain several skipped floor rows; further uncovered
interrupted-PC sites require qualification. No timing threshold was relaxed.
FastD reduces *some* individual IRQ costs and missed frames, but is rejected by the
paired-geometry stress matrix below.

## FastD strict matched pans

12 paired directed tests, phase 2300, four BIOS/speed profiles for 16 (saw), 19 (oil),
1B (unchanged control). Each run covers at least 1,021 measured frames. Strict gate
requires no increase in peak floor error, bad frames, invalid VRAM resumes, reset,
outside-table writes, timer reload or maximum ACK-to-floor-write cycles.

| Stage | Profile | Speed | Floor px R3→D | IRQ cycles R3→D | D frames >8 | Verdict |
|---|---|---|---|---|---:|---|
| 16 | aes:japan | standard | 5→5 | 1042→934 | 0 | PASS |
| 16 | aes:japan | turbo | 5→10 | 1042→934 | 2 | REGRESSION |
| 16 | neogeo:euro | standard | 5→8 | 1036→934 | 0 | REGRESSION |
| 16 | neogeo:euro | turbo | 5→5 | 1022→962 | 0 | PASS |
| 19 | aes:japan | standard | 3→5 | 1042→898 | 0 | REGRESSION |
| 19 | aes:japan | turbo | 5→5 | 1036→934 | 0 | PASS |
| 19 | neogeo:euro | standard | 5→5 | 1022→830 | 0 | PASS |
| 19 | neogeo:euro | turbo | 5→5 | 790→898 | 0 | REGRESSION |
| 1b | aes:japan | standard | 5→5 | 790→790 | 0 | PASS |
| 1b | aes:japan | turbo | 5→5 | 790→790 | 0 | PASS |
| 1b | neogeo:euro | standard | 5→5 | 1022→1022 | 0 | PASS |
| 1b | neogeo:euro | turbo | 5→5 | 1022→1022 | 0 | PASS |

**8 PASS, 4 REGRESSION, 0 incomplete.** All 1B controls pass. Saw AES Turbo is a
real regression (5→10 px; two frames above 8). Saw MVS Standard and oil AES Standard
increase floor peak; oil MVS Turbo increases peak IRQ latency. Hence fastD is rejected.

## Bench changes retained

- `tools/mame/raster_detail.lua`: explicit support for 2/3/4-row observation based on timer;
  evaluate every represented row. The 3/4-row modes are experimental, not released.
- `tools/mame/test_combat_performance.py`: require valid raster timing diagnostics and
  optional explicit `--max-floor-px`, `--max-raster-cycles` and existing `--max-missed`.
  Bare replay PASS without these limits is not a release qualification.
- Automated tests: 4 combat-result tests, 10 DM field tests, 11 cadence tests passed;
  25 total. Full build tests were last executed at R3, not repeated in this round.
- Reproducible experiments and numerical logs supplied separately from the cumulative
  R3 + R4 bench source diff. The experiment code is deliberately not in the production patcher.

## Next release gate

Keep the native pair timing and seek unambiguous low-latency handling of the remaining
SCB3 busy cases (especially the skipped floor rows). Require per-profile cadence and
matched floor geometry/IRQ improvements, then all stages and other R3 unresolved items,
including solo CPU transitions and campaign, hardware visual/audio validation, other
formats. Only then refresh IPS/patcher, merge main and generate the requested C32.

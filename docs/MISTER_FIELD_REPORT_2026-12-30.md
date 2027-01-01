# MiSTer field report — 2026-12-30

Work in progress; **not a release**. Reference: `87fe3c031daaf4ef8c251becf054a0ba283ff340` (main, 2026-12-28). The Dec 29 user-supplied compact NEO matches that revision's published C32 output: SHA256 `62c7d95077034d8dcd32a630d3c97bb1c2d43549f0360e6e5b5760784ce23d0b`. The user field report uses MiSTer, AES Japanese BIOS, Standard, P1 vs CPU Death Match. The tests below use MAME 0.276 on the existing user C32 image, not MiSTer hardware or the standard image. No audio qualification.

## 15 issues, in report order

| # | Field issue | Status |
|---|---|---|
| 1 | Red R title visual difference | Open; reference comparison needed. |
| 2 | Torn right edge of victory dialogue | Visible in provided factory/Kidd captures; open. |
| 3 | Metal Mesh scrolling only on jumps | Open; stage 1C camera/layer movement observed on 1020/1021 active frames in MAME pan, not equivalent to physical reproduction. |
| 4 | Metal Mesh seam | Visible in provided close-up; open, no sprite geometry correction applied. |
| 5 | CPU stays down until countdown | Source cause located; old CPU path explicitly bypassed, code reservation now used for result/bonus shims. No change. |
| 6 | Native Japanese status over DM life bar, saw | Corrected in isolated C32 candidate and qualified on focused MAME tests below; physical test pending. |
| 7 | Saw background jump on shark/moving left | Open; special cadence still misses 8 updates in 538 frames. Pan floor improved in tested Turbo path, but original combination not reproduced. |
| 8 | Versus / next match transition | Open; white lightning frame alone not proof of unintended behavior. Need event-by-event sequence. |
| 9 | Wall Spike floor | Open; stage 19 baseline pan passes, stage-specific trap sequence still needed. |
| 10 | Dragon sound on electric hit | Open; no audio tests. |
| 11 | Laser flicker / slowdowns with Kidd shark | Open; guarded two-player special test measured 1 missed update, simultaneous trap not covered. |
| 12 | Oil flicker / slowdowns with shark | Open; guarded two-player special test measured 0 missed, simultaneous trap not covered. |
| 13 | Ring with/without mines floor | Reproduced on 17 (12px, one frame over 8px); 1B baseline pan max 5px. Not fixed. |
| 14 | Mines high jump blue stripe/flicker | Open; stage 18 baseline pan has 9px error on one frame. High-jump sequence not yet qualified. |
| 15 | Zeus dash alignment / interlace-like appearance | Open; TV scanline/camera moiré must be distinguished from actual sprite alignment. |

## #6 — isolated fix

The native FIX status writes from PC 00A010 overlap the DM bar. The existing oil/cage bank's length-neutral bar printer guard is extended only to ID0=16; a previous broad guard experiment regressed raster in other arenas. Save/reuse top row start after bar transformation; clear native status bytes 106072 / 106172 after bar drawing. Do not copy this guard to every bank without testing.

Source changes: `src/asm/b2code.s`. The local verification candidate is produced by `tools/build/dm_saw_hud.py`, pinning the input SHA and verifying the code and adjacent helper/table digests, then transferring the corresponding existing guard within the same virtual address. This is not a full assembler rebuild. Only 59 bytes in the saw P2 control window differ; all other banks, header, graphics and sound remain identical. Candidate SHA256 `2d24e58c69fc32bf5017178d4b42c04cc06ad688a25427aee668ed3d6eed2f15`. MAME software list verification passed for both generated local test sets. The NEO is not included in this archive.

The new read-only observer is `tools/mame/dm_hud_probe.lua`.

### Japanese AES solo fight, 2,500 active frames

| Metric | Baseline | Candidate |
|---|---:|---:|
| Native conflicting FIX writes | 2180 | 0 |
| Frames with both complete HUD rows | 2289 | 2500 |
| Damage events | 32 | 32 |
| Trap damage events | 14 | 14 |
| Peak sprite columns | 88 | 88 |
| Player/background drops | 0 | 0 |

2398 of 2500 frame state rows match exactly. First divergence frame 4628; final damage frame moved by one frame (4647 → 4648). Equal damage and trap counts do not establish cycle-identical gameplay.

### Saw pan tests, 1,021 active combat frames each

| Profile | Native overlap baseline → candidate | Floor max baseline → candidate | Candidate decor/raster/floor |
|---|---:|---:|---|
| AES JP Standard | 620 → 0 | 5 → 5px | PASS |
| AES JP Turbo | 1110 → 0 | 10 → 5px | PASS |
| MVS EUR Standard | 0 → 0 | 5 → 5px | PASS |
| MVS EUR Turbo | 0 → 0 | 5 → 5px | PASS |

All four candidate tests: no reset, invalid VRAM resume, out-of-table or reserved palette write; complete bar 1091/1091 measured observer frames including non-combat sampling boundaries.

### Other baseline pans (AES JP Standard, 1,021 combat frames each)

| Stage | Max floor error | Frames >8px | Floor assertion |
|---|---:|---:|---|
| 17 | 12 | 1 | FAIL |
| 18 | 9 | 1 | FAIL |
| 19 | 3 | 0 | PASS |
| 1B | 5 | 0 | PASS |
| 1C | 0 | 0 | PASS |

Stage 17 two skipped writes at frame 3075, rows 203/204, interrupted PCs 00C07E and 00BE6A, expected X246/244, actual X256. Verify native writer semantics and VRAM restore before extending stage-local classifier. This is a measurement, not an instruction to blindly whitelist PCs.

### Kidd actual command replay, 538 frames per case

Two-player test with guarding opponent, not solo CPU; does not reproduce simultaneous oil/laser hazard.

| Stage, move | Baseline missed updates | Candidate missed updates |
|---|---:|---:|
| 16 Shark Upper | 8 (5 during special) | 8 (5 during special) |
| 15 Shark Upper | 0 | Not tested |
| 1A Shark Upper | 1 | Not tested |
| 1B Aerial Shark Kick | 0 | Not tested |

Stage 16 average 58.306 updates/s both, 111 hitstop frames both, raster max 2px both. Not a cadence fix.

## CPU recovery provenance

`src/asm/b2code.s` CPU getup slot jumps to skip. The project commit
https://github.com/nic034/worldheroesperfectR/commit/8d0df07771336b6524d3db3f1fbeeec3b0f0599d
removed the randomized recovery path, reusing its slot for match/bank exit handling. Restoring the old block blindly would overwrite those fixes; allocate a non-overlapping slot and test both recovery and the countdown, result screen, next-stage and continue paths.

## Release gate

Build-tool suite: 252 tests, 249 passed, 3 skipped. Six new targeted tests passed, including validation on the exact reference image. Source full rebuild and standard/MiSTer output, all-arena stress, audio comparison, CPU getup, transition matrix, and physical MiSTer/NeoSD regression remain pending. No new official IPS, no merge or publication. Preserve other formats and the current release until the remaining gates pass.

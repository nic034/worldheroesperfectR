# WHPR — follow-up of the Dec 30 MiSTer report (local checkpoint R2)

Reference `main`: `87fe3c031daaf4ef8c251becf054a0ba283ff340`, checked on
https://github.com/nic034/worldheroesperfectR/commit/87fe3c031daaf4ef8c251becf054a0ba283ff340.
Input: owner's Dec 29 NeoSD C32 image, matching released SHA256
`62c7d95077034d8dcd32a630d3c97bb1c2d43549f0360e6e5b5760784ce23d0b`.
Test runtime MAME 0.276; Japanese AES and European MVS, Standard/Turbo where specified.
This is not a release, not verified on real NeoSD or MiSTer; no GitHub main
merge, no updated published patcher/IPS. No original ROMs, graphics, or audio in
the checkpoint. All gameplay runs below use the user's local game image.

## Field list (numbering unchanged from the previous report)

| # | Issue | R2 disposition |
|---|---|---|
| 1 | Red R title | Measured. Same three RGB colors; different dark-red distribution. No color/art edit. Need intended reference from real hardware if change warranted. |
| 2 | Right edge of victory dialogue | Reproduced on DM and also observed in the normal-mode scene. The rectangular frame itself is intact; the narrow right margin still shows background. Need confirm intended clipping; no fix. |
| 3 | Metal Mesh scrolling only on jumps | Open; earlier directed pan did not reproduce physical behavior. |
| 4 | Metal Mesh seam | Open; no geometry edit. |
| 5 | CPU stays down in Death Match | Targeted candidate restores old CPU recovery probability and count gate; AES/MVS directed countdown + next-match and human control checks pass. Natural campaign, all characters and hardware pending. |
| 6 | Native Japanese status over DM life bar (saw) | Prior targeted correction retained, see previous report. |
| 7 | Saw background jump / shark | Open; earlier special cadence not resolved. |
| 8 | Versus and match transition | Two directed routes in JP AES passed without exception/reset; no explanation of reported flash; open. |
| 9 | Wall Spike floor | Open; previous pan pass not sufficient. |
| 10 | Dragon wrong voice on electric hit | Open; no audio qualification. |
| 11 | Laser flicker / slowdowns with shark | Open; simultaneous hazard not covered. |
| 12 | Oil flicker / slowdowns with shark | Open; simultaneous hazard not covered. |
| 13 | Ring with/without mines floor | Stage 17 targeted pan correction passes all 4 profiles, stage 18 unchanged vs prior. Specific ring 1B and field gameplay pending. |
| 14 | Mines high-jump blue stripe/flicker | Attempt rejected for incorrect VRAM resume and MVS regression; original issue open. |
| 15 | Zeus dash alignment | Open; screen/scanline camera effect not ruled out. |

## #1 — title readback

Two 8,000-frame JP AES title runs (reference and previous saw candidate):
`TITLE_RESULT normal=224 reveal=126 shine=200 errors=0 appearances=2 leakage=0`.
Three captured PNGs byte-identical across those runs. User-visible colored R
vs other letters use the exact same measured 3 red RGB values. R crop has
524/1300 (40.3%) dark red RGB (176,0,8); other-letter crop has 931/5036
(18.5%). Bright red RGB (247,0,8): 642 vs 3031; orange-red (255,52,0):
134 vs 1074. Different gradient distribution, not evidence of distinct palette.
No change; not a physical or external-stock-reference comparison.

## #2 and #8 — victory dialogue / transitions

Directed trace: JP AES Standard, Captain Kidd (ID11), DM stage schedule
16 → 16 → 19, native roster selection, forced stage and accelerated KO.
Reference and saw candidate both: 3 fights, 2 wins, 2 edges, zero exceptions,
zero resets, 5 bank writes. Ninety-one visual samples per run (69 exactly
equal); the earlier HUD fix changes some gameplay/bonus samples.
In the DM victory dialog at frame 3558 the box occupies x16..303, while
the outside-right x304..319 margin shows a sliver of underlying stage.
Normal-mode Kidd victory (frame 7715, Jungle) also shows background outside
the right border. The same kind of margin effect is therefore not limited to
the DM saw path; physical reference needed to justify a clipping change.
A normal-mode quote observer produced other bonus rather than actual quote
samples; only the inspected frame 7715 is used as evidence.
The original report's particular lightning/white-flash sequence was not
reproduced. No transition or graphics changes committed.

## #5 — restore CPU recovery without reusing result/bank-exit bytes

Original project source path before the regression:
https://github.com/nic034/worldheroesperfectR/commit/8d0df07771336b6524d3db3f1fbeeec3b0f0599d
The CPU getup dispatcher previously always skipped the recovery path.
Its former in-bank reservation is now occupied by result and no-fast-forward
routines, so reintroducing the old code there would break these fixes.

Use a separate 80-byte fixed P1 helper at CPU addresses 0x2F390..0x2F3DF
(in the otherwise empty existing Turbo movement reservation); guard it
against occupancy; cap Turbo code before it. Change ten bytes at the
getup dispatcher (0x2F9B7E) in the five compact DM banks, preserving length
and following labels. Continue to the existing native human-input, skip,
and getup paths; preserve the third-fall guard, count 5..9, probability
via the original project progression/table gates. Source includes link-address
and exact assembled-byte checks; full GNU source assembly not performed in
this environment. Exact candidate code-window reproducer is SHA-pinned and
verified on the user's existing C32, with all non-P data unchanged.

Directed 1C Death Match (initial fall injected at life byte; no injection
of recovery or result state). To exercise the randomized path deterministically,
temporarily set the ladder progression to 15 only during countdown, restore
it on recovery or before result. The old candidate was expected to fail to
get up; new candidate rises twice then loses at the third fall. Logs record
actual count, life, match result and next-fight entry.

| Profile | Before | After |
|---|---|---|
| JP AES | 1 fall, 0 recoveries, next fight frame 4762 | 3 falls, 2 recoveries, next fight frame 6727 |
| EUR MVS | 1 fall, 0 recoveries, next fight frame 4762 | 3 falls, 2 recoveries, next fight frame 6682 |
| JP AES human no input | terminal frame 3358 | terminal frame 3358 |
| JP AES human A/B alternating | gets up frame 3181, HP 0x3C | exactly same |

First/second CPU recovery HP 0x3C/0x1E. Third countdown reaches 10; subsequent
match resets fall count. Not evidence of natural campaign probability, all
opponents, audio, or every possible transition, and no timing equivalence
claim for CPU recovery (intended behavior changes).

## #13 — stage 17 / Exploding Spike

Stage-local negative PC classifier window widened 0xC08E..0xC0AC to
0xC06E..0xC0AC. Covers observed native column-call return/setup at C07E.
Exactly two program bytes differ. Preserved stage 18 installation and other
banks. 1,021 active combat frames per directed pan; four profiles.

| Profile | 17 before → after | 18 before → after (shared-bank control) |
|---|---:|---:|
| JP AES Standard | 12 → 7 px PASS | 9 → 9 px OPEN |
| JP AES Turbo | 6 → 6 px PASS | 9 → 9 px OPEN |
| EUR MVS Standard | 8 → 8 px PASS | 6 → 6 px PASS |
| EUR MVS Turbo | 8 → 8 px PASS | 5 → 5 px PASS |

No reset, invalid VRAM resume or out-of-table write. Stage 18 metrics
match exactly. The new range may shift raster timing; full phase-stress
and actual hardware test remain required. Stage 1B not yet requalified.
Strict matrix report: 6 PASS, 2 OPEN, 0 REGRESSION; release gate fails.

## #14 — rejected Jungle (18) experiment

An experiment enabling additional negative-PC native classifier entries
BC98/BCE4/BCF0 changed IRQ timing and accepted an unsafe VRAM continuation.
JP AES Standard floor max 9 → 5 but one invalid VRAM resume; Turbo 9 → 9
and one invalid resume. EUR MVS Standard 6 → 15 px, Turbo 5 → 6 px.
Rejected. No experimental Jungle bytes in accepted local CPU candidate.
Original JP AES error occurs at 00BC98 and 00BCF0, depending on speed;
the latter can reuse the VRAM address, not safe to treat as a fresh setup.
A residual 9px error remains; actual field blue stripe and jump not qualified.

## Reproducible checkpoint

`git diff` includes the preceding saw guard and the new ring/CPU source
changes (not committed). The pinned code-only tools can reproduce the
local images from the existing owner-supplied image. Re-run the directed
fixture and compare before/after using the new matrix runner, enforcing
VALID/PASS vs OPEN/REGRESSION/INCOMPLETE rather than treating a missing check
or a pre-existing error as passed. The previous historical IPS scripts are
still pinned to their historical assemblies; do not silently overwrite
release outputs. Full source rebuild + new official IPS/patcher not done.

SHA256 chain:
- Previous saw image: `2d24e58c69fc32bf5017178d4b42c04cc06ad688a25427aee668ed3d6eed2f15`
- Ring: `c66bc1cfcdbee992cfa0a3a7e3520e87c0b056ffc5346a56bc5ef32407174ceb`
- Combined CPU: `c92edea718b8a98e2342d92e6f921b4dfa539925972a7d54e948af0f20689566`.

Build-tool suite: 261 run, 259 pass, 2 skip (toolchain/other unavailable
fixtures). Matrix observer logic: 5/5 pass. MAME software list verification
of local combined image: 1/1 good. None of these checks alone is proof of no
bugs or a complete release build.

### Combined candidate matrix (R2, ring-before vs CPU-after)

32 directed runs (16 profile/stage pairs), 1,021 active combat frames each:
stages 16/17/18/1C × AES JP/MVS EUR × Standard/Turbo. The first MVS Turbo
stage-18 baseline launch failed with emulator fatal error (missing input
port IN5), before measuring any combat. Preserve that log; a separate
retry completed and matched the after run. This extra execution is logged
as a retry rather than suppressed. Matrix summary: 14 PASS, 2 OPEN
(the known JP AES stage 18 9px error in both speeds), 0 REGRESSION,
0 INCOMPLETE. All 16 before/after raster summary records are identical.
This is non-regression for these directed cases, not a physical or all-arena
qualification; release gate remains closed.

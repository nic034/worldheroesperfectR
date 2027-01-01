# R5 — Four failed Saw/Oil R4 pan cases

**Development checkpoint only; no production P-ROM change, no IPS/patcher refresh,
no GitHub merge, no definitive C32.** Main was rechecked with GitHub:
`87fe3c031daaf4ef8c251becf054a0ba283ff340`. Keep all other R3 field issues open
until individually qualified. The priority of this round was the four strict R4
pan failures, not completion of the remaining report or a physical hardware test.

Environment: owner-supplied R3 C32 and BIOS, MAME 0.276. The baseline image hash
is `22ab2366974ca4577b0764af697a409c05d57e59413327c276288a70d82f73dc`.
The original R3 pair timer 0x0301 is preserved in all five candidates. The new
candidate code uses temporary fixed-program development preview reservations and
is not production-compatible with all preview features without relocating it.
These are quarantined experiments, not ready-to-ship changes.

## Diagnostic findings

R4's four pan failures were three floor peak regressions and one IRQ peak
regression. The skipped BE38/BE5A/BE5C cases were in the native SCB3 writer
with D0 evolving from absolute address to doubled column index. A restore
must account for whether the most recent VRAM word has already been written.
The C2C8 read/clear sequence cannot simply be classified as fresh address;
its current VRAM address cannot always be derived from the available registers.
C428 is an SCB1 return, D2 having advanced by A1; a direct decoder verifies
the same two instruction guards and reconstructs the previous column endpoint.

- E: direct column-kind decoder; guarded BE SCB3 restore.
- F: extra mirror SCB3 restore, BDF8 completed-object return, C2BE completed-tail
  return. This made one floor case better but raised IRQ peaks.
- G: remove the expensive broad mirror path, retain specific early SCB4 restore.
- H: classify BE66/BE6A as fresh address after completed SCB3 writes.
- I: narrow C1A6..C1D6 next-column preparation path, preserving C2BE/C2C2 and
  original fallback for other PCs. Recheck all four previously failing pans.

All five candidate hashes were independently reproduced by the bundled guarded
P-only experiment script. None of the candidate binaries is included.

## Pan matrix — four exact replay/profile combinations

R3 is the baseline. R4 D is shown for context, E–I are new runs (20 matched pans,
1,021 measured frames each, start phase 2300). Strict status is the existing
`dm_field_raster_matrix.compare`, no relaxed threshold.

| Candidate | Stage | Profile | Speed | R3→candidate max px | ACK-to-write cycles | Frames >8px | Strict |
|---|---|---|---|---|---|---:|---|
| fastD | 16 | aes:japan | turbo | 5→10 | 1042→934 | 2 | REGRESSION |
| fastD | 16 | neogeo:euro | standard | 5→8 | 1036→934 | 0 | REGRESSION |
| fastD | 19 | aes:japan | standard | 3→5 | 1042→898 | 0 | REGRESSION |
| fastD | 19 | neogeo:euro | turbo | 5→5 | 790→898 | 0 | REGRESSION |
| fastE | 16 | aes:japan | turbo | 5→16 | 1042→830 | 1 | REGRESSION |
| fastE | 16 | neogeo:euro | standard | 5→8 | 1036→1040 | 0 | REGRESSION |
| fastE | 19 | aes:japan | standard | 3→5 | 1042→1040 | 0 | REGRESSION |
| fastE | 19 | neogeo:euro | turbo | 5→5 | 790→996 | 0 | REGRESSION |
| fastF | 16 | aes:japan | turbo | 5→10 | 1042→1140 | 2 | REGRESSION |
| fastF | 16 | neogeo:euro | standard | 5→5 | 1036→1140 | 0 | REGRESSION |
| fastF | 19 | aes:japan | standard | 3→5 | 1042→906 | 0 | REGRESSION |
| fastF | 19 | neogeo:euro | turbo | 5→5 | 790→1080 | 0 | REGRESSION |
| fastG | 16 | aes:japan | turbo | 5→8 | 1042→830 | 0 | REGRESSION |
| fastG | 16 | neogeo:euro | standard | 5→5 | 1036→1110 | 0 | REGRESSION |
| fastG | 19 | aes:japan | standard | 3→5 | 1042→1110 | 0 | REGRESSION |
| fastG | 19 | neogeo:euro | turbo | 5→5 | 790→840 | 0 | REGRESSION |
| fastH | 16 | aes:japan | turbo | 5→8 | 1042→830 | 0 | REGRESSION |
| fastH | 16 | neogeo:euro | standard | 5→5 | 1036→830 | 0 | PASS |
| fastH | 19 | aes:japan | standard | 3→5 | 1042→830 | 0 | REGRESSION |
| fastH | 19 | neogeo:euro | turbo | 5→5 | 790→840 | 0 | REGRESSION |
| fastI | 16 | aes:japan | turbo | 5→5 | 1042→830 | 0 | PASS |
| fastI | 16 | neogeo:euro | standard | 5→5 | 1036→830 | 0 | PASS |
| fastI | 19 | aes:japan | standard | 3→5 | 1042→830 | 0 | REGRESSION |
| fastI | 19 | neogeo:euro | turbo | 5→5 | 790→830 | 0 | REGRESSION |

**I: 2/4 strict passes**. Both Saw failures resolve in this directed pan matrix:
AES Turbo 5→5 px, 1042→830 cycles; MVS Standard 5→5 px, 1036→830 cycles.
Oil AES Standard remains 3→5 px (IRQ improves 1042→830); Oil MVS Turbo remains
5→5 px but 790→830 cycles. No >8px frames or bad VRAM resumes in I's four pans.
These are targeted results, not qualification of all stages or full gameplay.

## Corrected matched cadence runs

An initial E/F diagnostic batch used the bench's default guarding opponent, not
the neutral opponent of R3/R4. Those results are NOT suitable for improvement
claims. The gate detected a settings mismatch; all five candidates were run again
with explicit neutral defense and phase tracing. R3 EUR MVS baseline was also
rerun with phase tracing enabled and reproduced its original 71 and 8 misses.
R3 AES JP baseline is the existing phase-traced neutral replay. All runs are
1,198 counted frames at the same boot offset, not the exact field solo CPU run.
The fastest R4 group-four+SCB3 result is used only as a **cadence target** (0/3
AES and 2/2 MVS), not as a validated visual reference. The geometry/IRQ reference
remains R3. More unmeasured groups count as inadequate evidence.

| Candidate | Profile | Stage | Misses R3→candidate | R4 target | Floor px R3→candidate | IRQ cycles | Unmeasured groups | Strict cadence-gate reasons |
|---|---|---|---|---:|---|---|---|---|
| E | aes:japan | 16 | 8→4 | 0 | 5→5 | 1022→996 | 165→124 | cadence target not met |
| E | aes:japan | 19 | 7→6 | 3 | 6→4 | 1022→830 | 86→77 | cadence target not met |
| E | neogeo:euro | 16 | 71→45 | 2 | 5→5 | 1022→996 | 148→213 | cadence target not met; more unmeasured raster groups |
| E | neogeo:euro | 19 | 8→6 | 2 | 6→3 | 1042→996 | 25→9 | cadence target not met |
| F | aes:japan | 16 | 8→5 | 0 | 5→5 | 1022→1080 | 165→130 | cadence target not met; peak IRQ latency increased |
| F | aes:japan | 19 | 7→6 | 3 | 6→4 | 1022→1140 | 86→78 | cadence target not met; peak IRQ latency increased |
| F | neogeo:euro | 16 | 71→67 | 2 | 5→5 | 1022→1080 | 148→170 | cadence target not met; peak IRQ latency increased; more unmeasured raster groups |
| F | neogeo:euro | 19 | 8→7 | 2 | 6→4 | 1042→1140 | 25→16 | cadence target not met; peak IRQ latency increased |
| G | aes:japan | 16 | 8→5 | 0 | 5→5 | 1022→830 | 165→127 | cadence target not met |
| G | aes:japan | 19 | 7→7 | 3 | 6→4 | 1022→830 | 86→69 | cadence target not met |
| G | neogeo:euro | 16 | 71→46 | 2 | 5→5 | 1022→830 | 148→185 | cadence target not met; more unmeasured raster groups |
| G | neogeo:euro | 19 | 8→7 | 2 | 6→4 | 1042→876 | 25→13 | cadence target not met |
| H | aes:japan | 16 | 8→5 | 0 | 5→5 | 1022→830 | 165→127 | cadence target not met |
| H | aes:japan | 19 | 7→7 | 3 | 6→4 | 1022→830 | 86→67 | cadence target not met |
| H | neogeo:euro | 16 | 71→46 | 2 | 5→5 | 1022→830 | 148→185 | cadence target not met; more unmeasured raster groups |
| H | neogeo:euro | 19 | 8→7 | 2 | 6→4 | 1042→840 | 25→13 | cadence target not met |
| I | aes:japan | 16 | 8→4 | 0 | 5→5 | 1022→830 | 165→120 | cadence target not met |
| I | aes:japan | 19 | 7→6 | 3 | 6→4 | 1022→830 | 86→68 | cadence target not met |
| I | neogeo:euro | 16 | 71→46 | 2 | 5→5 | 1022→830 | 148→271 | cadence target not met; more unmeasured raster groups |
| I | neogeo:euro | 19 | 8→6 | 2 | 6→4 | 1042→830 | 25→22 | cadence target not met |

I improves neutral replay cadence relative to R3 in all four cases (8→4, 7→6,
71→46, 8→6), but none meets the R4 cadence target; MVS saw coverage also
degrades (148→271 unmeasured groups). E gives 45 MVS saw misses but fails targeted
pans. Therefore I's two strict pan passes cannot close the bugs overall, and
no game code from R5 was integrated. Do not equate bare MAME replay PASS with
release approval.

## Kept bench change

`tools/mame/dm_raster_release_gate.py` compares the independent measured geometry
reference and cadence target, rejects changed ROM/settings across batches,
changed opponent, changed boot phase, incomplete or duplicated cases, missing
or inconsistent numerical diagnostics, geometry or peak IRQ regression, and
worse scanline coverage. Its four ROM-free tests passed; the DM field, combat
result, and cadence tests also passed: 29 in this round (14 + 4 + 11).
The checkpoint includes all measured numeric logs to reproduce the gate.

## Remaining work

Oil AES Standard: the worst skipped rows now occur at EA52/EA10 and BCAA;
do not allow the BIOS/service paths without proving the next VRAM access.
Oil MVS Turbo: the I peak at F9E8 is in a known native fresh-address region;
a direct guarded path is a plausible next experiment, but it has not been tested.
Then recover the R4 cadence target with pair-native timing or an equivalently
qualified adaptive raster, improve MVS coverage, run all stages/profiles and the
other still-open R3 report items. A complete campaign, physical MiSTer/NeoSD
validation and other-format build remain unqualified.

# R16 — SCB3 restore latency and single-read VBlank investigation (2027-01-01)

Status: OPEN; no new candidate qualifies. GitHub main checked identical to
87fe3c031daaf4ef8c251becf054a0ba283ff340 before testing. Source-only record.
MAME 0.276, stage16 MVS Euro, Kidd uppercut, neutral defense; 1,198 complete
video frames per replay. Control Y1 exactly reproduces R15 metrics.

## 1. SCB3 interrupt restore variants

Z1 replaces the bounded clear-tail address restoration test sequence with
SUBQ/MOVEQ/ADDX while preserving the original 16-bit address formula.
Z2 substitutes unsigned word comparisons only after the interrupted PC
has been bounded below EAD0 and offsets are provably within signed 16-bit
range. Z3 combines these changes. All retain Y1's VBlank guard byte for
byte. No timer period, native sprite sequence, graphics or sound data
changed. The new read-only trace joins each eligible measured IRQ group
to its original D3, VRAM address, MOD and observed address restoration.
Gate checks exact order, group identity, expected address, single restore,
timing and no doubles.

| Replay | missed | double | skipped raster | unmeasured | clear-tail groups | late groups | max ACK→restore cycles |
|---|---:|---:|---:|---:|---:|---:|---:|
| Y1 control | 25 | 0 | 294 | 248 | 553 | 118 | 430 |
| Z1 | 28 | 0 | 309 | 253 | 543 | 106 | 420 |
| Z2 | 26 | 0 | 515 | 221 | 518 | 97 | 412 |
| Z3 | 27 | 0 | 497 | 225 | 518 | 89 | 402 |
| Y2 | 25 | 0 | 305 | 247 | 551 | 118 | 430 |
| Y2-X2 stress | 45 | 0 | 669 | 172 | 450 | 61 | 430 |

All six actual replays have zero observed doubles, zero measured VRAM
resume or clear-tail restore errors, floor deviation peak 5 px,
native raster reload 0301, and peak ACK→floor write 762 cycles. These
are partial mechanical checks, not graphical equivalence or hardware
qualification. A 28-cycle reduction (6.51%) for the measured address
restore does NOT demonstrate reduced total CPU load or improved cadence.
Z1/Z2 gameplay differs from Y1; Z3 and Y2 match compressed Y1 gameplay,
but all candidates differ from S1. None meets the historical 2/1198
cadence target. Do not retain any new variant as a release candidate.

## 2. Attribute actual missed update intervals, not just measured groups

Repeat Y1 with per-frame PC-by-region native sprite bus trace. Cross-check
59,899 PC/region records against both aggregate PC totals and all 1,198
per-frame bus counts. Independent phase trace has 610 eligible clear-tail
ACKs, including the 553 measured raster groups and 57 ACKs not represented in that
measurement group window. Do not equate group coverage with all ACKs.
Seven of 25 missed frames contain an eligible ACK; nine of their exact
update-to-update intervals contain one or more eligible ACKs. Therefore
optimizing only the clear-tail path cannot address all of the observed
intervals. The data are association, not causation.

| Native writes per frame (median) | updated (1173) | missed (25) |
|---|---:|---:|
| SCB1 | 476 | 670 |
| SCB2 | 43 | 60 |
| SCB3 | 101 | 62 |
| SCB4 | 9 | 22 |
| VRAM address | 66 | 120 |
| VRAM data | 638 | 816 |

SCB1 writes and address setup are the next target; investigate actual
instruction timings and bounded redundancy at C3C4/C3C8, C54E/C552 and
C3F0/BC6C/BC9C/BCAE. Do not suppress writes or assume register values are
invariant across raster interrupts. No PC count is exact CPU occupancy.

## 3. VBlank single-read race

Y1 captured native video ACK at frame 3285 with interrupted PC E8A6,
inside the fallback path: entry at frame 3284, counter 0A09, then
native first poll actual and loaded counter 0A0A at cycle 7523. This is
consistent with a counter increment between the initial compare and the
fallback read. Frame 2465 is another bus-empty miss but entry is only
13 cycles before the previous frame boundary; retain conservative beam
guard, not a bypass.

Y2 reorders scope checks ahead of one eligible counter read. It uses the
exact same sampled value for fallback or explicit credit, retaining
snapshot+1, the entry beam interval [7C00,F800) and poll beam >=F800
requirements. Native out-of-scope fallback, stack and full overlay
register restoration retained. 244 bytes inside existing 248-byte
reservation. No new RAM or changed counter, timer or assets. New observer
records eligible read independently, checks first-poll value, and audits
natural counter crossings as well as explicit credits against beam
boundaries. Y2-X2 intentionally adds previously rejected mask change
as stress only; it is NOT a candidate for release.

Y2 shows 1,151 eligible reads, 21 explicit credits and no natural
crossings; no doubles, stack imbalance or boundary violations.
At frame 3285 Y2 credits 0A09 vs actual 0A0A and has an update in that
frame. Four missed frame IDs are recovered (3285, 3289, 3296, 3301),
four newly missed (3288, 3295, 3300, 3303); total unchanged. The two
bus-empty misses become one. Y2-X2 also has zero doubles, 27 credits,
one natural qualifying crossing, but 45 missed frames vs Y1-X2's 28.
Y2 yields more skipped raster writes than Y1, therefore reject even
though the specific counter-read race is addressed in this replay.
Neither Y2 nor stress case has qualified all arenas.

## 4. Decision and next steps

All five experiments fail the one-case strict pre-screen against the
unchanged S1 geometry, reference gameplay and historical cadence target.
No new full four-case matrix is justified for a failing candidate.
R15 four-case gate remains 0/4. The new raw SCB3 IRQ and per-frame PC
audits are enforced by the runner and by release gate when declared or
present. All 173 ROM-free unit tests passed (131 DM, 11 cadence,
4 combat, 17 natural-video, 10 raster). No numerical threshold relaxed.
Keep Y1 as private comparison only (not a release). Investigate SCB1
transfer CPU cost and address/setup overhead in actual update intervals,
then repeat full MVS/AES 16/19 qualification with verified frame boundary,
zero doubles, gameplay equivalence and raster coverage. No GitHub merge
and no final NeoSD C32 image. Real Neo Geo/NeoSD hardware remains untested.

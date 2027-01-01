# R12 — stage 0x16 sprite CPU cost and raster interruptions
Status: OPEN, no release candidate. Remote main checked unchanged at
87fe3c031daaf4ef8c251becf054a0ba283ff340 before the experiments.
All experiments use the owner's same local S1 revision. MAME 0.276, same
neutral Kidd uppercut, MVS Euro, 1198 measured cadence frames, same boot
phase. The accepted reference remains S1; targets from R11 remain unchanged
(AES16/AES19/MVS16/MVS19: 0/3/2/2 missed updates).

## Instrumentation and evidence
New non-debugger sprite bus tracer records native VRAM writes/reads by SCB,
PC and cycle, with cross-accounting gate. Independent S1 MVS16 replay
reproduces 41 missed updates and the R11 compressed gameplay sequence.
775419 measured data writes (589388 SCB1), 95929 address writes, 9256 modulo
writes, 23317 reads, no out-of-SCB data writes. Minimum observed data gap
12 emulated cycles (not a board timing certification). Median data writes
642 on updated frames, 641 on missed; address writes 66 vs 110; elapsed
bus-span cycles 36602 vs 64054. The missed frames do not simply contain
more VRAM data. Address/setup and interrupt contention merit isolation.

Opt-in debugger CPU trace measures native sprite/object/IRQ spans. The
diagnostic changes the replay timing (MVS16 36 rather than 41 misses),
so is rejected for cadence release decisions. MVS median sprite span:
36690 vs 69143 cycles (updated vs missed); subtracting measured overlapping
IRQ-body intervals, 36644 vs 53076 cycles; object span 31252 vs 48376
after subtracting measured IRQ bodies. This subtraction does not measure
exact exclusive execution cost: exception entry/RTE costs are not
included, and timing is observational rather than causal. AES16 sprite
span 36840 vs 70336; net observed IRQ bodies 36788 vs 54046. True native
IRQ2 ACKs 30066 AES / 31357 MVS; the other 1198 writes in each trace at
2F92B8 are not IRQ entries. Both CPU accounting audits pass.

## Candidate screen (no debugger)
| Candidate | Missed updates /1198 | Skipped raster samples | SCB3 window skipped | Max floor error px | Max ACK-to-write cycles | Gameplay equivalence vs S1 |
|---|---:|---:|---:|---:|---:|---|
| S1 | 41 | 312 | 107 | 5 | 762 | PASS |
| U1 | 51 | 529 | 134 | 5 | 762 | FAIL |
| U2 | 35 | 475 | 141 | 5 | 762 | FAIL |
| U3 | 43 | 543 | 75 | 5 | 762 | FAIL |
| U4 | 36 | 165 | 0 | 5 | 764 | FAIL |
| U5 | 39 | 302 | 28 | 5 | 764 | FAIL |

U1 reduces redundant branching, U2 rotates mask before carry test, U3
combines. U4/U5 constrain the saw classifier to the observed SCB3
post-write range. All 107 sampled S1 rows in BCCA/BCCE/BCD0 satisfy
0x8200 + saved interrupted D0/2 + 1 and native modulo 1. U4 eliminates
skips in that range in this replay, not all raster omissions. Its other
coverage gaps increase from 249 to 284; U5 272. Both add 2 cycles to
peak ACK latency. All five fail the compressed gameplay-sequence gate,
all fall short of the 2-miss target; none are eligible for promotion.
All pass the sampled transfer and bus accounting checks; no peak floor
regression or reserved palette writes observed. This is not a full
visual, other-arena, real-console or NeoSD validation. All five removed
from release consideration; never combine rejected changes.

Next isolate address/setup under raster interruption, and optimize
bounded hot paths only with state/attack/damage equivalence, frame
coverage, IRQ latency and unchanged VRAM writes. Repeat the exact
no-debugger MVS16 replay before broadening; then AES/MVS 16/19, directional
pans and remaining ring/other-stage tests. No GitHub merge or final C32.

# R14 — VBlank credit and sprite deadlines (2027-01-01)
Status: **private diagnostic candidate, not qualified for release**.

Base: main 87fe3c031daaf4ef8c251becf054a0ba283ff340, local S1 geometry.
All numbers below are from MAME 0.276, Kidd Shark Upper, Death Match,
neutral input, 1,198 complete cadence frames per case. No hardware claim.

## 1. VBlank
R13 evidence showed 19 misses with no native sprite bus activity in the
MVS arena 0x16 replay. A one-read diagnostic intervention at the native
wait, bound to exactly one recorded counter increment, was evaluated
under three policies. It never writes the original counter.
W1 unrestricted: 17 credits, 26 misses; W2 neutral + stable inputs +
no hitstop: 7 credits, 32 misses; W3 stable inputs + no hitstop:
11 credits, 28 misses. All have zero double updates, maximum measured
floor error 5 px and peak ACK-to-floor-write 762 cycles. All diverge from
the strict compressed state/attack/damage replay sequence, although the
damage signature matches. Diagnostic trace is always rejected by release
gate, including cadence-only target mode.

## 2. Native implementation trial
The W4 control and W5 credit implementation compact eight repetitive
overlay service blocks inside an existing interval; the original watchdog
and polling compare remain, and the saved counter is a stack word, not
new persistent RAM. W4 always reads the native current value; W5 consumes
one already-observed crossing only in the specified MVS stage16 live
combat path. The original counter is not written. Caller register
preservation was checked by construction, native stack equality was
measured at wait/poll on all covered pairs. This is not a full native
control-flow proof for every mode/menu.

| metric | S1 | W4 | W5 |
|---|---:|---:|---:|
| Missed video-frame updates | 41 | 36 | 22 |
| Double updates | 0 | 0 | 0 |
| Misses with no bus activity | 19 | 14 | 0 |
| Credits observed | n/a | 0 | 20 |
| Max measured floor error (px) | 5 | 5 | 5 |
| Max observed ACK-to-floor-write (cycles) | 762 | 762 | 762 |
| Skipped raster samples | 312 | 357 | 328 |
| Unmeasured raster groups | 249 | 266 | 262 |
| VRAM resume errors | 0 | 0 | 0 |

W5 improves observed cadence by 19/41 (46.3%), but the strict target is
2 misses. 1,176 paired native waits, including 20 credits and 1,156
fallbacks, validate without stack imbalance. W4 also passes native
accounting for 1,162 waits. Both are NOT_EQUIVALENT to S1 for the
compressed state/attack/damage trace; damage sequence alone matches.
A fixed video-time input replay is sensitive to cadence, so the sequence
difference is not alone proof of a game logic defect, but it does not
permit equivalence certification. Strict raster coverage also regresses.
Do not merge W4/W5 or claim W5 is safe.

## 3. Sprite deadline diagnostic
All 22 W5 missed frames have native sprite activity, versus 22/41 S1.
18 of 22 lie in update-to-update intervals shorter than 1.5 frame
periods, four in longer intervals. The missed-vs-updated median of
native sprite-bus address writes is 122 vs 66, data writes 821.5 vs 638,
SCB1 writes 670 vs 476, and bus envelope 71,410 vs 36,583 cycles.
The new overlap diagnostic found 570 qualified raster ACK observations
inside those missed-frame bus envelopes (median 26 per missed frame).
These observations do not prove that the sprite transfers consumed the
entire interval, nor that additional raster IRQs were missed; use exact
deadline timing and graphics coverage independently. Prior rejected
sprite micro-optimizations are not reintroduced.

## 4. Harness
Native credit accounting reconstructs observed wait pairing and counter
increments, verifies SP and fallback reads, rejects out-of-scope credits,
missing raw observations and double updates. Release gate refuses
diagnostic credit probes by metadata or log marker and rechecks native
raw trace if present. Sprite/IRQ overlap is descriptive and never
substitutes for a graphical or release pass. Unit suites: 142 tests
passed (100 DM + 11 cadence phases + 4 combat results + 17 natural-video
+ 10 raster probe).

## 5. Four-case strict release result
All four W5 runs completed. Native credit trace passed on every case.
Zero credits outside MVS stage16, zero double updates, zero measured
VRAM resume errors. The two other stage19 runs and AES stage16 preserve
their cadence counts, but do not reach the independently selected
historical cadence target.

| Profile/stage | S1 misses | W5 misses | Target | Gameplay |
|---|---:|---:|---:|---|
| AES 16 | 3 | 3 | 0 | PASS |
| AES 19 | 7 | 7 | 3 | PASS |
| MVS 16 | 41 | 22 | 2 | NOT_EQUIVALENT |
| MVS 19 | 8 | 8 | 2 | PASS |

All cases fail the strict gate; the MVS16 and AES16 unmeasured group
counts increase and MVS16/MVS19 skipped samples increase. See
strict-W5.json for independent references, raw metrics and reasons.
No GitHub merge or final NeoSD C32 build is authorized by these results.
The source-only checkpoint preserves the baseline and these rejected
experiments. Next: isolate sprite transfer deadlines with identical
logical inputs and full raster coverage before any release decision.

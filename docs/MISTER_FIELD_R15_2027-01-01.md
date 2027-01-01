# R15 — sprite deadline and VBlank beam-boundary audit (2027-01-01)
Status: OPEN; no candidate authorized for release. GitHub main checked
identical to 87fe3c031daaf4ef8c251becf054a0ba283ff340 before testing.
Source-only checkpoint; no game ROM, original asset, recording or BIOS.
MAME 0.276, owner's existing S1 and private W5, same 1,198 complete cadence
frames per replay (Kidd uppercut, neutral, stage16 MVS Euro).

## 1. Diagnose the existing 22 misses
W5 control reproduced 22 misses, no doubles, identical compressed gameplay
to R14 W5 and the same geometry/cadence metrics. 18 misses occur in
update intervals below 1.5 frame periods, 4 in longer intervals. All have
native sprite activity. Following update markers occur 7,521–16,491 cycles
into the next video frame (descriptive; not an exact savings budget).
The existing summary cannot distinguish a scheduled missing IRQ from a
late/early scanline observation. New optional read-only raster-groups.tsv
records every eligible group and the coordinates of the following ACK.
The gate reconciles sample, skipped-write, unmeasured and measured-frame
counts with the existing independent summary. It never considers an
unmeasured coordinate a pass.

W5: 262 unmeasured groups = 136 late + 126 early/same. 118 late groups
occur at BC04/BC06/BC0A/BC0C (clear-tail), all have a floor write and
next ACK three scanlines later (expected two). 124 early groups at FA14
have a floor write and next ACK one scanline later. FA14 follows a
native IRQ-masked credits writer. These are observed scanline
discontinuities, not 262 confirmed missing hardware interrupts.

## 2. Bounded sprite-mask timing experiment
Replace immediate BTST of sign bit plus BEQ by width-matched TST plus BPL.
Keep mask rotation, data-write PCs/order, loop count, increment and assets
unchanged. X1 puts NOP before branch; X2 puts it after branch. No prior
rejected early-rotation optimization was included. This is safe-equivalence
hypothesis only; IRQ timing may change. Results reject both micro variants.

| Replay | missed | double | skipped | unmeasured | floor px peak | IRQ cycles peak |
|---|---:|---:|---:|---:|---:|---:|
| W5 control | 22 | 0 | 328 | 262 | 5 | 762 |
| W5-X1 | 45 | 0 | 655 | 183 | 5 | 762 |
| W5-X2 | 33 | 1 | 603 | 181 | 5 | 762 |
| S1-X2 | 52 | 0 | 561 | 189 | 5 | 762 |
| Y1 | 25 | 0 | 294 | 248 | 5 | 762 |
| Y1-X2 (stress only) | 28 | 0 | 567 | 180 | 5 | 762 |

All three X variants fail compressed gameplay equivalence. W5-X2 is
rejected at the VBlank accounting gate even before raster checks, so
its raster metrics were read independently from the completed raw log.
Lower unmeasured counts alone do NOT imply a graphical improvement.

## 3. New safety defect found and guarded
W5-X2 doubled native service markers in frame 3341 at cycles 17 and
172603. VBlank ACK was at 143; native counter write was at 3255.
The first service read the preceding counter, then the native W5 helper
credited the increment at first poll 9547, despite the prior service
already being in the same video frame. The native counter condition is
therefore insufficient. A second read-only repeat reproduced this
failure (33 misses, 1 double) and captured entry beam F801, poll FE01.
A second W5-control repeat reproduced 20 credits, all crossing frames,
all entry beam below F800 and poll at/above F800. W5-X2 has 24 credits,
one same-frame and two entry-at/after-F800 (including the same-frame
credit). F800 is the existing stage16 raster blanking bound; the
additional check conservatively rejects an entry on this boundary.

Y1 saves both beam and native counter on the stack, preserving native
W5 checks, all overlay argument instructions, and stack/register restore.
Require the entry beam in [7C00,F800), poll beam >=F800, and exactly
one elapsed counter increment. No changes to timer/counter, no extra
persistent RAM or new reservation. Original service interval E7BA–E8B2
is exactly filled (248 bytes). New beam audit correlates credit to actual
video-frame boundaries and entry/poll beam, with strict rejection of
same-frame or out-of-range credits. All previously unqualified credit
candidates need raw beam evidence to enter the release gate.

Y1: 1,173 native wait pairs, 21 credits, 1,152 fallbacks, balanced stack,
no doubles, no same-frame credits. Y1-X2 independently stressed the
guard: 1,170 pairs, 24 credits, 1,146 fallbacks, zero doubles. This is
not proof of universal safety, because the guard changes the replay
timing as well. Y1 improves W5 raster skipped groups 328 -> 294 and
coverage gaps 262 -> 248, but loses 3 cadence frames versus W5 (25 vs 22).
Compared with S1 (41 misses), Y1 retains a net 16-miss improvement.
Y1 and Y1-X2 both fail compressed gameplay equivalence to S1; damage
sequence alone matches. Y1 still has 23 bus-active and 2 bus-empty misses.
No release: target remains at 2 misses, and R14 W5 is unsafe under the
tested perturbation. Do not silently restore W5 or claim a release.

## 4. Four-case strict release result
All four Y1 runs completed with zero double updates, zero measured
VRAM resume errors, and native beam/wait accounting PASS; other three
cases had zero native credits. Strict target remains 0/3/2/2.

| Profile/stage | S1 misses | Y1 misses | Target | S1/Y1 skipped | S1/Y1 unmeasured | Gameplay |
|---|---:|---:|---:|---:|---:|---|
| AES 16 | 3 | 3 | 0 | 65/55 | 123/127 | PASS |
| AES 19 | 7 | 7 | 3 | 29/26 | 86/85 | PASS |
| MVS 16 | 41 | 25 | 2 | 312/294 | 249/248 | NOT_EQUIVALENT |
| MVS 19 | 8 | 9 | 2 | 14/28 | 25/21 | PASS |

All cases fail the strict gate; stage19 MVS loses one missed-frame
count and increases skipped writes. No change to measured floor peak
or IRQ peak beyond S1. Do not equate that with absence of visual
regression. 152 ROM-free unit tests passed (110 DM + 11 cadence + 4
combat + 17 natural-video + 10 raster). No merge/final C32. Next:
isolate clear-tail deadline from the 23 residual bus-active misses,
then investigate early/late credits writer scheduling and the two
bus-empty misses without removing the new beam safety condition.

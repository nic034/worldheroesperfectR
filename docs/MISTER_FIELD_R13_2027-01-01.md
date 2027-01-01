# R13 — native sprite setup and VBlank wait diagnosis
Development checkpoint, not a release. GitHub main verified unchanged at
87fe3c031daaf4ef8c251becf054a0ba283ff340. Owner's existing S1 and MAME 0.276,
without debugger; 1198 cadence frames, same neutral Kidd uppercut replay.

## Expanded setup scope
R12 bus observer excluded native routines between C57A and CB1E even though
some contain VRAM accesses. The R13 observer covers the contiguous known
BB5E..CE80 window, explicitly versions its scope, and reconciles per-frame
address/modulo setup records with independent per-PC and per-frame bus
totals. It counts same-register full-word writes, not just identical values
written to data. Address writes may refresh the read buffer: equality
alone would not establish safe removal. This is native-window coverage,
not a claim that every external helper is covered.

Four S1 replays repeated the original gameplay signatures and cadence:
AES16/AES19/MVS16/MVS19 = 3/7/41/8 missed, targets 0/3/2/2 unchanged.
387585 observed address writes, none same-value. At BBFC, 4733 modulo
writes were all same-value (AES16 1195, AES19 1191, MVS16 1157, MVS19 1190).
Thus no redundant address write opportunity was observed in these
scenarios. Do not remove address setup based on the R12 correlation.
An independent BC04 tail probe verifies current VRAM address =
0x8200 + D3.w/2 and modulo 1 on every observed native clear-tail write.

## Four private candidates, MVS16, no debugger
V1 NOPs the redundant modulo write; V2 short branch over it; V3 TST.W D3
then branch; V4 TST.W D3 and NOPs. The latter preserve the write's post-
instruction flags on the known positive starting column, although IRQ
interruption boundaries may differ. All use exact S1 source/output hashes,
do not alter game assets or timer, and are **rejected**.

| Variant | Misses | Skipped raster samples | Coverage gaps | Peak floor px | Peak latency cycles | Tail checks (bad) | Gameplay |
|---|---:|---:|---:|---:|---:|---:|---|
| S1 | 41 | 312 | 249 | 5 | 762 | 60482 (0, wait re-run) | reference |
| V1 | 41 | 378 | 220 | 5 | 762 | 60482 (0) | PASS |
| V2 | 34 | 330 | 257 | 5 | 762 | 60875 (0) | FAIL |
| V3 | 43 | 362 | 236 | 5 | 762 | 60368 (0) | FAIL |
| V4 | 41 | 376 | 218 | 5 | 762 | 60482 (0) | PASS |

All pass sampled transfer/VRAM checks; none shows a measured peak floor
regression, but skipped raster samples increase in every variant. V2's
damage signature is unchanged but compressed state/attack/damage changes;
V3 changes damage as well. Tightened release comparison independently
rejects increasing skipped samples, cross-checks the log against JSON,
and retains all other existing gates. Strict original four-case result
is FAIL 0/4. The candidates do not reach the 2-miss target and must not
be promoted.

## Timing diagnosis
The deadline audit pairs actual native service markers across video frame
boundaries. On MVS16 41 missed video frames: 19 no native bus with a
containing interval >=1.5 periods; 8 with bus and >=1.5 periods; 14 with
bus and shorter intervals. This threshold is descriptive, not a weaker
release criterion. Bus envelope is elapsed time, not CPU occupancy.
R12 separate debugger replay yields 13 no-bus misses with median observed
native wait span 193694 cycles, and 23 bus misses with median 72558 sprite
span cycles. Debugger run is diagnostic only and not directly joined to
the uninstrumented replay.

New optional no-debugger wait counter trace records service marker E7B2,
initial wait read EAC6 and native VBlank lower-word counter update 927A.
It reconciles 1198 counter increments, 1157 service entries, 1157 wait
entries, 1157 paired snapshots, no partial pairs. 1138 pairs had no VBlank
counter increment between entry and wait, 19 had one increment.
The 19 wait frames match *exactly* the 19 bus-empty missed frames in the
same replay (wait-join.json). All 19 are long intervals; the wait is
started with the already incremented counter and then waits for the next
VBlank. The trace replays 41/1198 and has identical compressed gameplay
signature to S1, unchanged 5 px peak and 762-cycle peak.
This establishes the observed scheduling mechanism, not the safety of
skipping the wait. E7B2 is a native service marker, not a complete
simulation-state oracle. Native BIOS input sampling, exact update rate
and VRAM/raster synchronization must remain equivalent.

Next: prototype a bounded one-VBlank credit only after proving current
service has already crossed VBlank; preserve native wait on all other
paths and explicitly forbid double updates. Test native input sampling,
reset/transition/memory behavior, same gameplay equivalence, all raster
gates and the four-case target. Continue investigating the remaining
bus-active gaps separately. No tested bypass yet, no GitHub merge, no
final C32; no real hardware, full graphical or other-stage certification.
114 ROM-free tests passed (89 DM, 11 cadence, 4 combat, 10 raster).

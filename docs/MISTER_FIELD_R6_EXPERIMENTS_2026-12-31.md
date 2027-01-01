# R6 — Targeted saw/oil IRQ and wall-spike evidence

Development checkpoint, not a release. No push, merge, production patcher
update, or definitive C32. Main pinned and checked:
87fe3c031daaf4ef8c251becf054a0ba283ff340. The exact owner-supplied R3 and R5 I
images were rebuilt locally (SHA256 confirmed), using the restored MAME 0.276
environment. The actual compact converter template is `patches/neogeo.xml`,
not the sparse development template in `hash/`. AES ROM search requires the
owner-supplied BIOS under aes.zip; missing-BIOS attempts were discarded and
rerun with the same owner's supplied archive under that name, not downloaded.

## Raster candidates J and K (quarantined)

J coalesces common writer tails, adds a direct path for F9E0..FA15, which
the existing native saw code classifies as fresh VRAM address. K additionally
allows BCAA..BCB1 (SCB4 complete, SCB3 address setup before new data); the
compressed map's five zero-kind RTS locations and preceding ADD were checked
for both banks and the pinned fixed P-ROM. K removes the redundant runtime
RTS check only in this experimental pinned layout, retains the ADD guard.
Both use temporary preview reservations and neither is production integrated.
Both leave the timer reload 0301 unchanged.

Eight directed pans, 1021 measured frames each. Coverage is now a strict
release condition: a duplicate or missing coverage record or zero samples
invalidates a run; worse unmeasured samples or unequal frame count fail
comparison. This is deliberately stricter than the R5 graphical comparator.

| Variant | Profile/stage/speed | Peak floor px R3→test | Peak IRQ cycles R3→test | Unmeasured samples R3→test | Strict |
|---|---|---|---|---|---|
| J | AES JP 16 Turbo | 5→5 | 1042→782 | 81→124 | REGRESSION |
| J | MVS EUR 16 Standard | 5→5 | 1036→782 | 26→17 | PASS |
| J | AES JP 19 Standard | 3→5 | 1042→782 | 35→127 | REGRESSION |
| J | MVS EUR 19 Turbo | 5→5 | 790→838 | 6→7 | REGRESSION |
| K | AES JP 16 Turbo | 5→5 | 1042→782 | 81→59 | PASS |
| K | MVS EUR 16 Standard | 5→5 | 1036→782 | 26→17 | PASS |
| K | AES JP 19 Standard | 3→5 | 1042→782 | 35→86 | REGRESSION |
| K | MVS EUR 19 Turbo | 5→5 | 790→782 | 6→7 | REGRESSION |

All eight had zero observed invalid VRAM resumes. K fixes the oil MVS IRQ
peak, but still fails the strengthened evidence requirement. Oil AES floor
is not fixed; BCaa is no longer a top skipped PC in K, but BCf0/BCf4,
BE1C, EA52 remain. Do not copy the unsafe BCF0/EA service paths without
proving the next hardware access.

## Cadence — matched neutral special

All 8 complete 1198-frame runs, same opponent setting, boot phase, packed
palettes and phase trace. R3 and R4 targets use the prior independently
recorded reference replay and strict gate. J and K both FAIL gate in all
four cases. K lowers IRQ peaks but sacrifices part of R5 I's cadence gain.

| Profile/stage | R3 | R5 I | J | K | R4 target | Unmeasured groups R3→K |
|---|---:|---:|---:|---:|---:|---|
| AES JP 16 | 8 | 4 | 5 | 5 | 0 | 165→114 |
| AES JP 19 | 7 | 6 | 7 | 6 | 3 | 86→72 |
| MVS EUR 16 | 71 | 46 | 57 | 64 | 2 | 148→153 |
| MVS EUR 19 | 8 | 6 | 7 | 6 | 2 | 25→14 |

No candidate is selected for production. The MVS saw coverage is better
than I (271→153 for K) but still worse than R3 (148). Restoring R4 cadence
without geometry or coverage loss remains the next primary objective.

## Other R3 bugs: wall spikes (9) and ring (13)

On the exact R3, replayed native trap scenarios 17 and 19; AES JP both
passed state/damage/transfer/motion assertions. Initial MVS EUR checks
failed only the banking-sequence assertion because the direct runner did
not provide the exact P-ROM bank image. Rerunning with the complete local
reference and existing read-only 1 MiB bank-window comparison passed both
MVS cases. No rule was relaxed; old failure logs remain separately
labelled. This is directed mechanical qualification, not proof of the
reported trap-specific floor alignment.

New optional read-only raster observer at the same trap fixture, with the
same control actions and verified bank image. See numerical evidence below.

| Profile/stage | Measured frames | Peak floor px | Frames >8px | Bad VRAM resumes | Mechanical | Floor gate |
|---|---:|---:|---:|---:|---|---|
| AES JP 17 | 1747 | 10 | 2 | 0 | PASS | OPEN |
| AES JP 19 | 1547 | 7 | 0 | 0 | PASS | WITHIN_BOUND |
| MVS EUR 17 | 1786 | 8 | 0 | 0 | PASS | WITHIN_BOUND |
| MVS EUR 19 | 1587 | 5 | 0 | 0 | PASS | WITHIN_BOUND |

**Positive reproduction of an additional floor defect in 17 AES JP**:
frame 2414, interrupted PC BE3C, 9px error; frame 2568, CCE0/CCDE,
10/9px errors. The recorded trap hits were at frames 2434, 2916, 3530,
so this proves a geometry defect during the exact trap replay, not necessarily
on the hit frame itself. The state/transfer checks pass in all four cases,
and no invalid VRAM resumes, palette writes, resets or table writes were
recorded. The complete numerical logs are provided. The new
`dm_trap_raster_gate.py` rejects the AES 17 case instead of confusing the
native mechanical and IRQ integrity PASS markers with geometric acceptance.
Run all four again after a candidate fix; compare coverage, latency and
geometry against the recorded baseline. The exact visual fault on hardware
is still unqualified, as are the other R3 open items.

35 ROM-free regression tests pass (20 DM, 4 combat-result, 11 cadence).
The cumulative diff applies to the clean pinned main. Neither J nor K is
included in the release build path; their guarded reproducers are separate
experiments. Neither a definitive NeoSD C32 nor a GitHub merge was made.

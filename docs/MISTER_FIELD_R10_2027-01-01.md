# R10 — direct classifier shims, floor producer and redundancy audit

Development checkpoint, not a release. Exact Git main confirmed online:
87fe3c031daaf4ef8c251becf054a0ba283ff340. R9/S1 retained as the experimental
baseline. MAME 0.276 and the owner's locally supplied input. No protected
game assets included with this checkpoint.

## Ring 17
F1 optimizes the floor table loop in place, changes the timing of all stages
sharing banks 4, 5 and 6. Rejected: AES trap peak 10->13px, saw AES directed
pan 5->10px, oil AES pan 3->5px. Trap event sequence also differs. The first
producer audit incorrectly watched the consumer's 0600 buffer instead of
the producer's 0540 scratch buffer and yielded zero observations. That is
INCOMPLETE, not a valid arithmetic result. The revised observer requires
positive coverage and exact expected row counts.

P1-P9 keep all native classifier predicates, resume addresses and timer
reload 0180. They directly branch to the original native continuation,
bypassing the existing timing pads and second branches. P1 removes only
the old-safe pad; P3 includes all four shims. P2 and P4-P9 exhaust the
seven nonempty combinations of fast/compressed/high shims without
removing the old-safe pad. Only the stage-17 classifier in its shared
bank is edited; the other stage does not install this classifier.
The full matched gate retains strict 8px envelope, exact trap events,
same measured-frame count, no worse IRQ, coverage, VRAM and palette metrics.
The baseline is R3 (stage 17 is unchanged by S1).
All P-series observed floor producers are valid plain-row arithmetic
on these replays; wave rows were not exercised.

## Cadence and independent numerical observations
S1 replay with both new observers exactly reproduces the four existing
cadence counts and all four matched state/attack/damage sequences:
AES saw 3/1198, AES oil 7/1198, MVS saw 41/1198, MVS oil 8/1198.
R4 cadence target is still 0/3/2/2; aggregate strict gate remains FAIL 0/4.
This is not a new game-program optimisation or a completed campaign.

| Replay | Producer loops | Correct producer words | Comparable raster groups | All rows already equal to actual previous X | Of those, still wrote |
|---|---:|---:|---:|---:|---:|
| AES JP 16 | 357 | 28560 | 23973 | 921 | 897 |
| AES JP 19 | 69 | 5520 | 24278 | 837 | 832 |
| MVS EUR 16 | 810 | 64800 | 25134 | 955 | 907 |
| MVS EUR 19 | 68 | 5440 | 23933 | 840 | 837 |

All 104320 producer words agree with the independent arithmetic model.
No observed flag change during production, no user-mode stack, no
arithmetic mismatch, no partial loop. No wave rows in these four replays.
All four independent VRAMMOD audits PASS. Only around 3.5–3.8% of
comparable groups already equal the actual current floor address value.
That is an upper bound on this specific redundancy opportunity, not a
measured speedup; a hardware implementation would need a correct software
shadow of all floor writes (rendered VRAM address cannot be read back on
hardware). Avoid complicating this path without an overall performance
benefit. Producer optimisation is also bounded by its observed frequency.

The opt-in --floor-producer-audit fails on zero coverage, wrong row counts,
arithmetic mismatch, user-mode stack, changing wave flag, duplicate or
malformed records and observer errors. --raster-redundancy measures
unchanged groups read-only. The first neutral retry inherited rather than
explicitly passed the new flags, which the hardened harness stripped;
its four unchanged cadence values are retained but no audit claim is
made for it. The explicit-flag retry provides the observations above.

77 ROM-free unit tests passed (52 DM, 4 combat results, 11 cadence and
10 raster probe). No physical NeoSD/MiSTer/Geolith validation in R10.
No IPS update, merge, or definitive C32 pending qualification.

## Actual strict comparison matrix (stage 17)

| Candidate/profile | Peak floor px | Frames >8 px | IRQ cycles | Coverage gaps | Strict |
|---|---:|---:|---:|---:|---|
| F1-17-aes-japan-standard-trap | 13 | 2 | 646 | 531 | INCOMPLETE |
| F1-17-neogeo-euro-standard-trap | 8 | 0 | 646 | 750 | INCOMPLETE |
| P1-17-aes-japan-standard-trap | 19 | 2 | 646 | 510 | REGRESSION |
| P2-17-aes-japan-standard-trap | 10 | 2 | 630 | 489 | REGRESSION |
| P2-17-neogeo-euro-standard-trap | 8 | 0 | 718 | 708 | PASS |
| P3-17-aes-japan-standard-trap | 19 | 2 | 630 | 488 | REGRESSION |
| P3-17-neogeo-euro-standard-trap | 8 | 0 | 718 | 707 | PASS |
| P4-17-aes-japan-standard-trap | 10 | 2 | 646 | 513 | REGRESSION |
| P5-17-aes-japan-standard-trap | 10 | 2 | 630 | 491 | REGRESSION |
| P6-17-aes-japan-standard-trap | 9 | 2 | 646 | 517 | REGRESSION |
| P6-17-neogeo-euro-standard-trap | 8 | 0 | 718 | 719 | REGRESSION |
| P7-17-aes-japan-standard-trap | 9 | 2 | 630 | 500 | REGRESSION |
| P7-17-neogeo-euro-standard-trap | 8 | 0 | 718 | 716 | REGRESSION |
| P8-17-aes-japan-standard-trap | 9 | 2 | 646 | 519 | REGRESSION |
| P9-17-aes-japan-standard-trap | 10 | 2 | 630 | 486 | REGRESSION |

P7 is the best AES peak with improved IRQ and coverage: 10 -> 9 px, 646 -> 630 cycles, 512 -> 500 gaps; still two frames >8px. MVS P7 retains 8 px and improves IRQ 732 -> 718 cycles, but coverage gaps rise 710 -> 716. Reject for release. P2 retains the 10/8px reference geometry on AES/MVS and improves IRQ and coverage on both, but does not close AES floor defect. Retain P2/P7 as separate private experimental checkpoints. No qualifying overall candidate.

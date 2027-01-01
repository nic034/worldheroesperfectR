# R8 — Independent VRAMMOD audit and matched gameplay gate

Development checkpoint, not a release. GitHub's main ref was verified against
87fe3c031daaf4ef8c251becf054a0ba283ff340 through the GitHub connector. The
local checkout retained the R7 changes. R3 and previous L2/L3 experiments
are unchanged; no new game-program binary is promoted.

## Corrected non-regression gaps

1. The old first-VRAM-access audit checked the address only. The optional
   WHPR_RASTER_CONTEXT=1 observer now reads the emulator's saved VRAMMOD
   item at the interrupt, tracks a pending preservation obligation across
   address changes until the next main-loop write or explicit full-word MOD
   replacement, and separately accounts for partial writes and terminal state.
   A terminal obligation closes only if the actual saved register matches.
   Context trace rows are matched to summary counts. Absent/malformed
   summaries, zero real checks, missing trace rows, unresolved MOD or
   partial writes cannot qualify. The mode runner enforces the gate when
   the audit is requested. Superseded context observations mean the next IRQ
   arrived before an eligible main-loop VRAM access; they are not proof of
   correct restoration at that point.
2. The previous cadence gate matched BIOS, boot attempt, duration, state
   coverage and geometry, but did not check the actual sequence of attack,
   state and damage events. The new independent equivalence gate compares
   consecutive-deduplicated state/attack/life observations, validates the
   trace's frames and counts, and optionally joins the main raster release
   gate using --gameplay-reference. This does not claim full input or
   position equivalence, nor prove that an incomplete event sequence reflects
   a mechanics bug rather than missing updates.

## Final read-only audit, exact R7 replay reproduction

| Candidate | Case | Observed main accesses | MOD write checks | Explicit main replacements | Terminal state matched | Wrong MOD resumes |
|---|---|---:|---:|---:|---:|---:|
| R3 | AES JP trap 17 | 2129 | 941 | 1142 | 1 | 0 |
| R3 | MVS EUR trap 17 | 2692 | 1248 | 1411 | 1 | 0 |
| L2 | AES JP pan 19 | 1459 | 921 | 519 | 1 | 0 |
| L3 | AES JP pan 19 | 1459 | 923 | 519 | 1 | 0 |

All four: exact old raster metrics and trap events, no MOD error, no unresolved
MOD obligation or partial write. 4033 actual MOD write checks. The final
terminal matches are distinct from main-loop writes. The initial prototype
omitted trace observations (four zero-coverage runs) and was rejected by the
new gate; a second prototype kept the terminal guard open, and the final one
checks the real terminal register instead of inventing a next access.

The AES ring's BE3C resumes with a data write, modulo 0001. **CCDE and CCE0
first resume at a MOD write with previous modulo FE01**, rather than directly
at the subsequent address setup. This confirms a missing event in R7's
targeted trace. Oil BCF0/BCF4/BD00/BE1E lead to actual data writes with
modulo 0001; BE22 leads to an address write in the observed cases. These
are observed examples, not proof for every interrupt or native code path.

## Independent L2 vs L3 combat equivalence

| Case | Damage observations L2/L3 | State+attack+damage observations L2/L3 | Result |
|---|---:|---:|---|
| AES JP saw | 9/9 | 50/50 | PASS |
| AES JP oil | 2/2 | 43/43 | PASS |
| MVS EUR saw | 9/8 | 47/45 | NOT_EQUIVALENT |
| MVS EUR oil | 2/2 | 43/43 | PASS |

MVS saw has an identical prefix but L3 ends before the final two logical
transitions, including life reset from (109,129) to (119,119); this is not
evidence of a changed damage formula, but it is a non-equivalent replay.
The strict aggregate gate rejects all four for unmet cadence targets; MVS
saw additionally fails measurement coverage and gameplay equivalence.
Do not promote L3; retain L2/L3 separately.

66 ROM-free tests passed: 41 DM, 4 combat-results, 11 cadence, 10 raster
probe. Four live final context audits passed the new audit itself. No fix
of the remaining field geometry or cadence is claimed: stage 17 AES
remains 10px peak, L2/L3 AES oil remains 5px versus 3px R3; the other
remaining field bugs and physical hardware qualification stay open.
No main merge, IPS refresh or definitive C32.

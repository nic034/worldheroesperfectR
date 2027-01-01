# R7 — Ring trap diagnosis and preserved I fast paths

Development only, not a release. Exact Git main rechecked:
87fe3c031daaf4ef8c251becf054a0ba283ff340. R6 cumulative source applied
on a fresh checkout. Owner's existing C32 + BIOS and MAME 0.276 restored.
R3 reconstructed with identical SHA256
22ab2366974ca4577b0764af697a409c05d57e59413327c276288a70d82f73dc.
No ROM or other original media included.

## Stage 17: repeat positive reproduction and trace

Exact JP AES trap replay reproduced all R6 metrics: floor peak 10px,
2 frames above 8px, measured frames 1747, max IRQ 646 cycles,
512 unmeasured samples, zero bad VRAM resumes. Read-only target
trace recorded the actual next VRAM access at the three critical PCs:

| Frame | PC | Next access | Interrupted VRAM address | Evidence |
|---|---|---|---|---|
| 2414 | BE3C | data write at BE4E | 82E0 | saved D0 = 82E0; native SCB3 address setup already completed |
| 2568 | CCE0 | address at CC4E | 8259 | native MOD restore/RTS to BBCE, then independent address |
| 2568 | CCDE | address at BC6C | 8254 | native register/MOD restore/RTS to BBCE, then independent address |

These are measured contexts, not a universal proof. M1 adds exact BE3C
saved-D0 restore. M2 adds the two returns guarded by exact return address
BBCE. M3 additionally reuses the known BE1C/BE1E SCB2 and BE38..BE6A
SCB3 restore rules and native HUD/credits fresh-address regions.
Temporary fixed preview storage; incompatible with I's preview reservations.

| Candidate/profile | Peak floor px | Frames >8px | IRQ cycles | Coverage gaps | Bad VRAM resumes |
|---|---:|---:|---:|---:|---:|
| R3 JP AES | 10 | 2 | 646 | 512 | 0 |
| M1 JP AES | 12 | 2 | 646 | 509 | 0 |
| M2 JP AES | 15 | 6 | 646 | 511 | 0 |
| M3 JP AES | 21 | 2 | 672 | 520 | 0 |
| R3 EUR MVS | 8 | 0 | 732 | 710 | 0 |
| M2 EUR MVS | 15 | 16 | 780 | 855 | 0 |
| M3 EUR MVS | 87 | 7 | 818 | 1249 | 0 |

All mechanical assertions pass but geometry regresses. M2 misses move
to CC52/CC70/CC8C and F9EC; M3 misses move to the interior of the CC
uploader. M2 MVS and M3 differ in exact events/coverage, so the matched
gate cannot qualify them; their absolute geometry failures are still
recorded. M1 MVS was not executed. Reject all three. No R3 game code
changed for the release path. Next investigation must characterize the
full native upload, including VRAMMOD and next accesses, rather than
blindly adding a classifier case each time the sampled peak moves.

## Saw and oil — preserve I's decoder

L changes only I's high jump and 22 bytes in the verified motion preview
padding, accepting F9E8. L2 uses the entire already-classified F9E0..FA15
credits region; long upper bound checked first, then word lower bound;
branches into I's existing fresh path. 24-byte preview tail. No timer
or hot inside/column decoder changes. L3 adds a narrow BCD4 mirror rule
and shares the inside writer tail; its BCB2..BCE1/BE38..BE67 homologous
SCB3 instruction window is verified byte-for-byte before applying.
All are experimental, not ready for the production layout.

| Variant | Profile/stage/speed | Peak floor px (R3→test) | IRQ cycles (R3→test) | Coverage gaps (R3→test) | Strict |
|---|---|---|---|---|---|
| L | AES JP 16 Turbo | 5→5 | 1042→866 | 81→59 | PASS |
| L | MVS EUR 16 Standard | 5→5 | 1036→866 | 26→23 | PASS |
| L | AES JP 19 Standard | 3→5 | 1042→866 | 35→92 | REGRESSION |
| L | MVS EUR 19 Turbo | 5→5 | 790→866 | 6→5 | REGRESSION |
| L2 | AES JP 16 Turbo | 5→5 | 1042→762 | 81→49 | PASS |
| L2 | MVS EUR 16 Standard | 5→5 | 1036→762 | 26→23 | PASS |
| L2 | AES JP 19 Standard | 3→5 | 1042→762 | 35→88 | REGRESSION |
| L2 | MVS EUR 19 Turbo | 5→5 | 790→840 | 6→5 | REGRESSION |

L2 removes the credits region from the observed IRQ peaks; the MVS oil
peak moves to BCD4. All eight observed no invalid VRAM resumes.

## Same neutral special replay, 1198 counted frames

| Profile/stage | R3 | I | L | L2 | R4 cadence target | Unmeasured groups R3→L2 |
|---|---:|---:|---:|---:|---:|---|
| AES JP 16 | 8 | 4 | 3 | 3 | 0 | 165→123 |
| AES JP 19 | 7 | 6 | 6 | 6 | 3 | 86→65 |
| MVS EUR 16 | 71 | 46 | 41 | 41 | 2 | 148→249 |
| MVS EUR 19 | 8 | 6 | 7* | 7 | 2 | 25→19 |

*L MVS oil required a changed boot attempt (60 vs 0), so it is not a
matched comparison; L2 restores matching boot attempts. L2 improves
the two saw cadence counts over I, but loses 1 update in oil MVS.
Unmeasured saw MVS groups remain above baseline (249 vs 148).
L2 neutral floor maxima 5/3/5/3 and IRQ peak 762 cycles on all four.
None meets the R4 cadence targets (0/3/2/2); no release approval.

New strict trap comparison verifies exact recorded hit/damage/state
events and measured-frame count, unchanged timer reload, no worse
geometry, IRQ latency or unmeasured samples, invalid addresses or resets.
36 ROM-free tests passed (21 DM, 4 combat-results, 11 cadence).

## L3 — targeted SCB3 restore in BCD4

The guarded homologous writer sequence BCB2..BCE1 matches BE38..BE67.
L3 extends L2 with only the BCD4 restore using the previous tile address +1.
It does not change the timer reload or fast-path decoder.

| Profile/stage/speed | Peak floor px (R3→L3) | IRQ cycles | Coverage gaps | Strict |
|---|---|---|---|---|
| AES JP 16 Turbo | 5→5 | 1042→762 | 81→49 | PASS |
| MVS EUR 16 Standard | 5→5 | 1036→762 | 26→21 | PASS |
| AES JP 19 Standard | 3→5 | 1042→762 | 35→86 | REGRESSION |
| MVS EUR 19 Turbo | 5→5 | 790→762 | 6→5 | PASS |

All four: zero invalid VRAM resumes. Independent AES oil trace reproduced
the 5px peak, 762 cycles and 86 coverage gaps. Residual skipped IRQ contexts
include BCF0, BE1E, EA52, BD00, BCF4, BE22. The trace is evidence for
further diagnosis, not authority to restore an arbitrary interrupted address.

| Profile/stage | R3 | I | L2 | L3 missed updates /1198 | R4 target | Coverage gaps R3→L3 |
|---|---:|---:|---:|---:|---:|---|
| AES JP 16 | 8 | 4 | 3 | 3 | 0 | 165→109 |
| AES JP 19 | 7 | 6 | 6 | 6 | 3 | 86→67 |
| MVS EUR 16 | 71 | 46 | 41 | 48 | 2 | 148→191 |
| MVS EUR 19 | 8 | 6 | 7 | 7 | 2 | 25→21 |

All four neutral replays ran with matching boot attempts, no invalid
resumes, floor maxima 5/3/5/3, peak IRQ latency 762 cycles.
L3 improves directed pan coverage but worsens neutral MVS saw cadence
versus I and L2, therefore does NOT preserve every previous fluidity gain.
Do not promote L3; retain L2/L3 as independent experiments. Stage 17,
AES oil geometry, cadence targets and wider field issues remain open.
No main merge or final C32 release.

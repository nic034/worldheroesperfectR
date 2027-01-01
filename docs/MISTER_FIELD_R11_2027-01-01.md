# R11 — sprite-transfer IRQ audit, stage 17 isolation

Development checkpoint only. Main remains `87fe3c031daaf4ef8c251becf054a0ba283ff340`.
MAME 0.276; same private locally authorized R3 and S1 inputs and ROM mapping.
No protected game assets, BIOS, recordings or complete ROM are distributed in this checkpoint.

## Findings

Read-only `WHPR_SPRITE_TRANSFER_TRACE=1` requires the existing VRAMMOD
context observer and records real IRQ ACKs during the native sprite transfer
windows BC12..BF29 / CB00..CCE4: frame, line, interrupted PC, VRAM address,
modulo, registers, object column (A0+1C) and the first stack longword after
the exception frame (not necessarily a return address). Early files used
the historical name `return_pc`; the new gate reads either header.
The optional combat CLI `--sprite-transfer-trace` explicitly enables it.
The gate checks trace accounting, ranges, and the formula `8400 + column`
in the observed CC66..CC82 SCB4 window; require that window explicitly with
`--require-cc` to avoid treating missing coverage as a validation. Independent
resume checks remain necessary and do not establish complete visual equivalence.

P7 AES stage 17 replay: at frame 2568 scanline 230 PC CC6A, address 8458,
column 0058, MOD 0200; line 235 PC CC80, address 8453, column 0053, MOD FE01.
At frame 2414 scanline 201 PC BE38, D0=82E0 equals hardware VRAM address,
MOD 0001. These specific observations establish the formulas for those
samples only. Native fresh-address interval CB2C..CC4E was inspected; CC4E
writes the new address, and calls BCE6/BD02 perform arithmetic, not VRAM data.
The next observed access at CC6A is read CC70; at CC80 it is write CC82.
All observed SCB4-window rows in R11 matched the address formula; MVS
P7/Q1 and AES Q7 saw none there. No claim is made for unobserved paths.

## Private stage 17 replays

Q1..Q8 are independent **R3 + P7 ring-only** experiments; the fixed temporary
reservation used for them overlaps the S1 saw helper. They are NOT combined
S1 release candidates, and do not establish that saw gains are preserved if merged.
No timer or non-program byte changed. All outputs SHA-pinned in scripts.

| Variant / profile | Peak floor px | Frames >8 px | IRQ cycles | Coverage gaps | Strict |
|---|---:|---:|---:|---:|---|
| R3 AES reference | 10 | 2 | 646 | 512 | OPEN |
| R3 MVS reference | 8 | 0 | 732 | 710 | reference |
| P7 AES repeat | 9 | 2 | 630 | 500 | REGRESSION |
| P7 MVS repeat | 8 | 0 | 718 | 717 | REGRESSION |
| Q1 AES fresh BC setup | 14 | 2 | 630 | 490 | REGRESSION |
| Q1 MVS | 8 | 0 | 718 | 688 | PASS |
| Q2 AES fresh CB setup | 10 | 2 | 630 | 486 | REGRESSION |
| Q3 AES SCB4 address formula | 10 | 2 | 630 | 491 | REGRESSION |
| Q4 AES Q2+Q3 | 19 | 7 | 630 | 502 | INCOMPLETE |
| Q5 AES Q4+narrow BC | 20 | 11 | 766 | 862 | INCOMPLETE |
| Q6 AES exact BE38 | 14 | 2 | 630 | 493 | REGRESSION |
| Q7 AES exact BE38+CC80 | 19 | 2 | 630 | 493 | REGRESSION |
| Q8 AES exact CC80 | 13 | 2 | 630 | 481 | REGRESSION |

P7 MVS gap count differs by one from R10's 716; repeat here was 717.
All 11 replay logs report mechanical PASS and independent context PASS;
zero observed incorrect VRAM resumes, zero bad modulus, zero reserved
palette writes, no reset. **This is insufficient:** Q4/Q5 also fail replay
equivalence, and none of eight new variants reaches the AES 8px envelope.
Q2/Q3 leave BE38 error at frame 2414 and shift another peak to F9E4 at frame
3325. Q6/Q8 show that even exact-PC eligibility changes move the problem.
Reject all new program changes. The Q1 MVS-only pass cannot justify using
it on AES, and no combined release is qualified. Preserve S1 as the prior
private geometry/cadence baseline, P7 only as a separate experiment.

## Neutral cadence on unchanged S1

Four directed 1198-frame Kidd uppercut replays repeated the existing
3 / 7 / 41 / 8 missed updates, target 0 / 3 / 2 / 2. All independent context
and floor producer gates PASS. Release gate 0/4. The trace counted 2322
sprite-transfer IRQ ACKs, with no CC66..CC82 observations in the neutral runs.

| Profile/arena | Missed | Transfer IRQs | Missed frames with transfer IRQ | Mean transfers / missed frame | Mean transfers / other frame |
|---|---:|---:|---:|---:|---:|
| AES 16 | 3 | 247 | 3/3 | 7.333 | 0.188 |
| AES 19 | 7 | 139 | 6/7 | 4.571 | 0.090 |
| MVS 16 | 41 | 1794 | 22/41 | 3.366 | 1.431 |
| MVS 19 | 8 | 142 | 5/8 | 3.500 | 0.096 |

Association, not causation. 19 of 41 MVS saw missed frames have no IRQ in
these traced transfer windows. BC4A is the most common captured MVS saw PC
(222 observations; BC28 126, BC38 122, BC68 119). Next focus: break down
MVS saw missed frames by actual cycle cost and IRQ/foreground phase, not
blindly widen ring restore classifications. Quantify both groups; a ring
fix alone cannot be assumed to solve MVS saw cadence.

87 ROM-free unit tests passed (62 DM, 4 combat results, 11 cadence, 10 raster
probe). No hardware validation, public merge, published IPS update, or
final NeoSD C32: the required strict gate has not passed.

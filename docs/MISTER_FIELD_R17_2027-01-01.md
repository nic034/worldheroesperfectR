# R17 — independently qualified victory dialogue margin (January 1, 2027)

Base `e1f1a0ef5587b80c5aeb80fbb4bc34288923e937`, C32 SHA-256
`62c7d95077034d8dcd32a630d3c97bb1c2d43549f0360e6e5b5760784ce23d0b`.
MAME 0.276 recovered from the project owner's private runtime; original
stock inputs and BIOS supplied by the owner. No ROMs, BIOS, screenshots or
sound files included in this repository update.

## Issue #2: isolated ACCEPT (emulator and build qualification)

The quote margin delta changes only 96 data bytes: 16 in standard P1,
80 in P2, across six combat banks. All executable/timing code, sprite data,
FIX tiles, sound, header and C32 relocation remain unchanged. No R1–R16
combined timing experiment is included. The row script keeps its length,
frame tiles and terminator, using the existing opaque interior tile on the
outside-right margin. Source integration: `quote_margin.py` and `mkp.py`.

Paired JP AES directed Normal and DM solo sequences (accelerated KO fixture,
14,500 frames per run) preserve the entire logged state sequence, covering
8 Normal and 4 DM combat starts. The 550 captured transition images in each
mode pair exactly by filename. Changed captures: Normal 12, DM 15, with
all changed pixels inside x304..319/y152..215 and an all-black target margin.
All other 1,073 captures byte-identical in decoded RGB. The observer's
`results` counter stayed zero; these are visually qualified transitions,
not a claim of natural campaign completion or 12 actual wins.

Four independent neutral-defense Kidd Shark Upper directed C32 matches
(1,198 complete cadence frames per replay):

| Stage/profile | Missed before → after | Skipped raster before → after | Max floor | Max ACK→floor cycles |
|---|---:|---:|---:|---:|
| 16 MVS EUR | 71→71 | 163→163 | 5 px | 1022 |
| 16 AES JP | 7→7 | 71→71 | 5 px | 1022 |
| 19 AES JP | 7→7 | 29→29 | 6 px | 1022 |
| 19 MVS EUR | 8→8 | 14→14 | 6 px | 1042 |

All metrics, all seven raw trace files per scenario (including per-frame
cadence, raw IRQ phases, floor, VRAM resumption and raster groups) and
compressed gameplay equivalent; zero doubles. Independent `quote_release_gate.py`
requires identical traces, positive bounded visual delta and equal state
sequences; this is a data-only gate, NOT a relaxed cadence optimization gate.
Historical S1/Y1 targets remain open: the 71 missed MVS frames in the
published baseline are not claimed fixed. Earlier private Y1/R16 candidates
already included the quote correction; they remain unqualified and excluded.

## Issue #6: isolated REJECT

The restored R1 saw-HUD candidate has the known focused visual improvement,
but in new stage16 neutral special replays MVS skips rose 163→187 and AES
missed updates 7→8. All measured floor maxima stay 5 px. Do not promote this
candidate. The other experimental corrections (mesh, ring/Jungle raster,
CPU recovery, sound cue dispatch, sprite and VBlank optimization) are still
open for isolated qualification; no new result is claimed for them.

## Export and release integrity

Both stock A and B complete 48/48 patcher checks; all 24 output components
identical. Standard and C32 NEO match the independently generated test
candidates byte-for-byte; BackBit/Darksoft and standard output regions
verified against MAME. Three MAME software set audits passed (C32 base,
C32 candidate and standard candidate). Patcher preflight and the historical
strict raster gate are retained. The base IPS stage and C32 relocation
IPS are unchanged. Standard NEO SHA-256
`9d8481cb67549ca3c69f1538cee7ac951946b871cd06374be0c957b4c3edb246`;
C32 SHA-256 `19548b9bc07b9da67bca11ecd3754cefdcdb517c72610e7943c938a8e06fa93f`.
This is a stock-IPS rebuild, not a new from-scratch cross-assembler build.
MAME qualification does not replace physical MiSTer/NeoSD acceptance or
resolve the remaining cadence gate. [Numeric result](evidence/WHPR_FIELD_R17_2027-01-01.json).

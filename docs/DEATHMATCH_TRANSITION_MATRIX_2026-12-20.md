# Death Match arena transition qualification — 20 December 2026

**ROM/IPS release: `31654ca`.** No program or IPS bytes were changed in this
qualification. The complete directed arena matrix was exercised in MAME 0.276,
using AES UniBIOS 4.0, both native speed choices, and Janne. This complements
the [Janne/Fuuma reboot replay](RASTER_TRANSITION_JANNE_FUUMA_2026-12-20.md).

## Scope and method

The eight arena identifiers are 0x15–0x1C (banks 2, 3, 4, 4, 5, 6, 5, 2).
The ordered 8 × 8 matrix includes same-arena transitions. Six walks per speed
cover all 64 edges exactly once. Each walk uses the native single-player
Death Match ladder: choose Janne and speed through the game UI; use the existing
stage diagnostic latch to direct the next arena; observe 180 live gameplay
frames per entry and accelerate the KO. Result, opponent announcement, bank
handoff, loading, interrupts and next fight run natively. This is not a
full-duration natural-play campaign nor a physical cartridge timing test.

Two AES sets were tested separately: the C32 layout with the standard NeoSD
C-address bit-18 alias model, and the unmodified normal MAME export. MVS testing
uses the normal export with Europe BIOS and targets the bank-4 exits. CPU
exception and reset observers remained armed. AES bank-event assertions check
the actual native word write, expected previous/new bank and interrupt mask.
Raster observers measure floor alignment, VRAM address resume, out-of-table
writes, A6 validity and interrupt-to-write cycles.

## AES results

| Layout | Speed | Qualified edges | Floor samples | Max floor error | Max ACK→write cycles |
|---|---|---:|---:|---:|---:|
| NeoSD C32 alias model | Standard | 64/64 | 434,397 | 7 px | 1,160 |
| NeoSD C32 alias model | Turbo | 64/64 | 434,354 | 8 px | 1,124 |
| Normal MAME | Standard | 64/64 | 434,397 | 7 px | 1,160 |
| Normal MAME | Turbo | 64/64 | 434,354 | 8 px | 1,124 |

Each row covers 11,520 active post-transition frames. Every AES transition
passed; zero CPU exceptions, resets, bad VRAM resumes, out-of-table writes,
invalid A6 or floor frames above the bench's 8-pixel threshold. All 128 bank
writes per layout qualified; every bank-4 exit had the safe classifier
`$2F9E3E`. The two layouts produced matching aggregate raster results.
Eight normal-layout AES shell launchers returned 2 because the scratch
wrapper was edited during their execution; the native MAME PASS, normal
shutdown/average-speed output and full row evidence are present in each log.
The other four launchers returned zero. The shell defect is not a CPU reset.

### Negative controls

* The optimized pre-fix kit `4702b48` again fails on 0x17 → 0x16 in Turbo:
  stale classifier `$2F7DAE`, illegal opcode at `$2F7E04`.
* The pre-residual-optimization kit `61a2ba2` also has a distinct historical
  stale classifier `$2FFEE8` when leaving Jungle (0x18). The six cross-bank
  destinations 0x15, 0x16, 0x19, 0x1A, 0x1B and 0x1C fail in **both** speeds;
  the same-bank exits 0x17 and 0x18 work. The old matrix stops at faults:
  Standard 32 observed passing, 6 failing, 26 not reached; Turbo 33 passing,
  6 failing, 25 not reached. No untested old edge is counted as a pass.
  All corresponding edges pass on the final release.
* Cycle timing is path-dependent: a short Turbo 0x1C → 0x1C replay measured
  646 cycles on both versions. Another 0x19 → 0x15 replay interrupts different
  PCs/scanlines (826 vs 1,072 cycles), so the measurements do not establish
  a matched-path latency increase or prove every path has identical latency.

## MVS complementary qualification

Three walks per speed covered 27 distinct directed edges (54 total),
including all 16 outgoing pairs from 0x17 and 0x18 in each speed. All reached
the next active combat without resets or CPU exceptions. The early bank tap
does not survive MVS slot mapping in the first two walks; the RAM bank,
native CPU/IRQ and raster observations still ran. A supplemental late-tap
walk per speed observed all five native writes, with a protected word write
and restored classifier. This is not a full MVS 64-edge matrix.

Two **historical** one-frame floor alerts remain open:

| Speed | Edge | Current maximum | Control maximum |
|---|---|---:|---:|
| Standard | 0x15 → 0x19 | 12 px | 12 px |
| Turbo | 0x19 → 0x17 | 28 px | 28 px |

They reproduce at the same frame and raster location on `61a2ba2` with
only the six-byte bank-handoff repair applied to allow the diagnostic route
to finish. The control was local and is not a new patch release. No other
floor frame exceeded 8 px in the tested MVS edges; bad resume, out-of-table
and invalid-A6 counts are zero. Do not interpret next-fight PASS as a claim
of pixel-perfect MVS output. Physical timing and both remaining visual
alerts are open.

## Export verification

The official patcher regenerated MAME, normal NEO, C32 NEO, Darksoft and
BackBit exports. MAME's software audit passed; all 24 regenerated chip files
match the tested normal set. The export verifier reconstructs the normal
NEO, Darksoft and BackBit chip data and compares all 24 files byte-for-byte.
C32 P1 is identical and the intended C32 relocation changes 16,160 P2 bytes;
none intersect the 212 optimization bytes or the six-byte transition repair.
This establishes data equivalence, not execution on MiSTer, Geolith, Darksoft,
BackBit or physical NeoSD hardware.

| Export | SHA-256 |
|---|---|
| WHPR.neo | de9036a08e08afab7b99675f50b4e779eb4414639a58315f0830e7d9e2832b3a |
| WHPR_NeoSD_C32.neo | 46f9fbfbefee80ae6ca11b635b5a8a8b6d82d32d16f7f10a80f28764d260458e |
| WHPR_Darksoft.zip | ba70a49e49c4f0b60f2bfda9ff77f33034ef3cd5870654796198e5a05d2d4184 |
| WHPR_BackBit.zip | 4dd53eeaa33f7d186f2f7eeadbb17bf88d132b836ce77d56e69b5d1cdafedbb8 |
| whpdm.zip | 4cf6877e42fb970f5e5cc16c357079eb00ebb07dcc290b9ff8eeddc61ec08b77 |

## Reproduce

The [December 26 strict transition gate](MVS_TRANSITION_GATE_2026-12-26.md)
now selects the late MVS bank probe and fails on visual errors separately from
transition completion. The historical results above remain unchanged.

Use the separately generated software-list sets and user-provided BIOS ROMs.

```sh
python tools/mame/test_deathmatch_transitions.py \
  --mame /path/to/mame --bios-dir /path/to/bios \
  --after /path/to/corrected-set --before /path/to/old-set \
  --out /path/to/results --workers 8
python tools/mame/test_deathmatch_transitions.py \
  --mame /path/to/mame --bios-dir /path/to/bios \
  --after /path/to/normal-set --system neogeo --critical-only \
  --out /path/to/mvs-results
```

For the supplemental MVS walk use the same MAME setup with
`DRIVE_SCRIPT` pointing to `deathmatch_transition_mvs_bank.lua`,
`WHPR_TRANSITION_ROUTE=17,17,19,18,18,17` and both values
`standard` / `turbo` of `WHPR_DECOR_SPEED`. The trace observer records
the interrupted PC and scanline for the diagnostic comparisons.

[Machine-readable evidence](evidence/deathmatch-transition-matrix-2026-12-20.json)
contains routes, row fields, results, log hashes, bank events, historical
controls and export fingerprints. No ROM images or BIOS files are committed.

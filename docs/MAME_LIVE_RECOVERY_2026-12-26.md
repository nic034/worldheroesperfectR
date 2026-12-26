# Live MAME recovery and gameplay results — December 26, 2026

**Release gate: FAIL.** This historical run tested the December 20 C32 payload.
The [subsequent standard baseline](MAME_STANDARD_VISUAL_BASELINE_2026-12-26.md)
recovered and independently tested the exact standard ROM payload. This change updates test infrastructure and evidence;
the release program, patcher, manifest and IPS archive remain unchanged.

## Runtime and input provenance

MAME 0.276 was restored from the owner's previously saved Debian packages.
The MAME ELF SHA-256 is
`b2dc14200a8318a5e123ad58491e68a4473fd14cfafd2e075c40600ad38cdf86`.
PortAudio v19.7.0 was built from unmodified upstream OSS sources; the runtime
has no unresolved shared-library dependencies. Startup and software audits passed with the owner's local AES/MVS BIOSes.
Tests use no audio output; audio correctness and physical timing are untested.

The owner's existing `WHPR_NeoSD_C32_2026-12-20_19-16-07.neo` matches
the historical C32 SHA-256
`46f9fbfbefee80ae6ca11b635b5a8a8b6d82d32d16f7f10a80f28764d260458e`.
The local mapper `tools/mame/prepare_existing_neo.py` round-trips all 24
chips without adding or changing any payload bytes. The private evidence records the output fingerprints and verification details.

Seven chip fingerprints differ from the standard XML (P2 and C3–C8).
The exact December 20 standard ZIP
(`4cf6877e42fb970f5e5cc16c357079eb00ebb07dcc290b9ff8eeddc61ec08b77`)
was not recovered; the older standard set found locally was not gameplay
qualified here. Neither ROMs nor BIOSes are included or committed.

## MVS directed Death Match transitions

| Live campaign | Standard edges | Turbo edges | Raster verdict |
| --- | ---: | ---: | --- |
| Six Euler walks per speed | 64/64 | 64/64 | PASS; peak 8 / 5 px |
| Two historical critical walks per speed | 22/22 | 22/22 | FAIL; 12 / 28 px |
| Combined coverage | 64 unique + 22 repeated | 64 unique + 22 repeated | FAIL |

All 172 observed handoffs reached the next fight with strict native bank
proof and no exceptions/reset. The two independent campaigns comprise 188
fight entries (180 active frames each). Both historical glitches recur in
the critical context despite clean exhaustive-route observations:

| Speed | Edge | Peak |
| --- | --- | ---: |
| Standard | `0x15 -> 0x19` | 12 px, one frame |
| Turbo | `0x19 -> 0x17` | 28 px, one frame |

No invalid A6, out-of-table or bad resume was recorded in the affected entries.
The bad samples did not have a recognized floor writer (`writer_pc=0`),
which is a localization clue, not proof of the underlying cause. These are
route-dependent transient raster faults, not demonstrated bank failures.
Full mode now always includes the historical critical walks in addition to
all 64 edges per speed. Applying the new gate offline to the two actual
reports retains both failures. No renderer or timing patch is inferred.

## Input-only full-life gameplay

The native runs exposed three observer bugs: real MAME reports `v0.276`,
Death Match starts at `0x77` life per fighter instead of Normal's `0xc0`,
and state 7 can denote the Death Match result/ladder rather than a final
ending. The corrected observer keeps strict full-life and native ending
checks instead of relaxing them.

| Corrected runner case | Outcome | Rounds / matches | DM peak floor |
| --- | --- | --- | ---: |
| MVS Janne, DM Standard | PASS | 1 / 1 | 5 px |
| MVS Janne, DM Turbo | PASS | 1 / 1 | 5 px |
| MVS Fuuma, DM Standard | PASS | 1 / 1 | 6 px |
| MVS Janne, Normal Standard | PASS | 2 / 1 | not measured |
| MVS Janne, Normal Turbo | PASS | 3 / 1 | not measured |
| MVS Janne, DM Turbo Continue | PASS | 2 / 2 | 6 px |
| AES Janne, Normal Standard | PASS | 3 / 1 | not measured |
| AES Janne, DM Standard | FAIL raster; gameplay PASS | 1 / 1 | 10 px |

The Continue case lost naturally, accepted the native prompt, completed a
second fight and observed the following native handoff. The MVS Standard
Janne win also proved a natural `0x1a -> 0x16` handoff. The AES DM failure
occurred in arena `0x16`, one bad frame in a 6306-active-frame round. It is not dismissed
because the native match completed normally.

Seven of eight final-run cases passed. Earlier observer revisions retain
two incomplete/failed classes (initial life rejection and incorrectly
classified ending); an earlier corrected-life Fuuma Turbo match also
passed with 8 px peak and no bad frames, not repeated with the final observer.
All 3,344 planned full-life cases are **not** qualified. No two-player full
matches, complete natural campaigns, audio, physical cartridge/core timing,
all special attacks or matched performance baseline were qualified here.
Normal measures cadence, not the DM-specific floor coordinate contract.

Detailed machine-readable live evidence (entry counters, native bank writes,
critical diagnostics, log hashes and lifecycle results) is retained privately
for the project owner; only aggregate measurements are published here.
The no-ROM tests cover the corrected observer and the critical-context gate.

## Reproduce

Use the pinned owner-provided inputs locally; the mapper never downloads
a game image. For standard release qualification, reconstruct the standard
export with your own original inputs and the released kit. Do not equate
C32 and standard layouts.

```sh
python tools/mame/prepare_existing_neo.py --neo /private/existing.neo \
  --expected-neo-sha256 46f9fbfbefee80ae6ca11b635b5a8a8b6d82d32d16f7f10a80f28764d260458e \
  --template patches/neogeo.xml --out /private/c32-test
python tools/mame/test_deathmatch_transitions.py --mame /path/to/mame \
  --bios-dir /private/bios --after /private/c32-test \
  --system neogeo --out /private/mvs-all
python tools/mame/test_natural_gameplay.py --mame /path/to/mame \
  --bios-dir /private/bios --romset /private/c32-test \
  --expected-rom-sha256 YOUR_LOCAL_ZIP_SHA256 \
  --out /private/natural-gameplay --fighters 5 7 --goal match
```

See the [natural qualification](NATURAL_GAMEPLAY_QUALIFICATION.md) and
[transition procedure](MVS_TRANSITION_GATE_2026-12-26.md). Fixes must be tested
against the exact standard and C32 inputs, with matched before/after routes
and no latency regressions, before publishing any changed IPS.

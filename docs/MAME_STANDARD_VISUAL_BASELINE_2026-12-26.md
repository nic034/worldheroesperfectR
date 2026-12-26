# Standard release visual and gameplay baseline — December 26, 2026

**Release gate: FAIL.** This is a baseline of the existing published ROM, not
a game-code fix or a new IPS release. The exact standard release data is now
available and audited. See the [earlier C32 live recovery](MAME_LIVE_RECOVERY_2026-12-26.md).

## Pinned fixtures

- The owner's original version A and B archives both pass archive-integrity
  checks (14 chips; C1 CRCs `aecd5bb1` and `cd30ed9b`, respectively).
- The existing public IPS kit was recovered and verified against
  [SHA256SUMS](../patches/SHA256SUMS). Both originals were processed locally
  with the unchanged release patcher. All 24 output chips are byte-identical
  between A and B and match the published standard software-list hashes.
  The generated standard and C32 NEO fingerprints match the
  [release manifest](../CHANGELOG.md#current-kit-identification).
- The generated standard ZIP container is not the historical dated ZIP;
  the ROM payload is verified byte for byte, and the XML matches the
  published one. MAME 0.276 software-list verification passed.
- AES UniBIOS 4.0 and MVS Europe BIOS; no audio output. ROMs and BIOSes
  are private fixtures and are not included in this repository.

## Full-life input-only gameplay

Each case starts a real full-life solo match using controller inputs, not
forced damage or injected results. Across Janne and Fuuma, both modes,
profiles and speeds, 16 matches (26 rounds, 77,787 active frames) completed.
The native lifecycle passed all 16 after re-evaluating the recorded DM draw
evidence with the corrected parser. The combined gate passed 13/16.

| Profile/speed | DM Janne | DM Fuuma | Normal Janne/Fuuma |
| --- | --- | --- | --- |
| AES Standard | FAIL: 10 px, 1 frame, stage `0x16` | FAIL: 10 px, 3 frames, stage `0x1a` | 2/2 PASS |
| AES Turbo | PASS: 5 px | FAIL: 15 px, 13 frames, stage `0x1a` | 2/2 PASS |
| MVS Standard | PASS: 5 px | PASS: 6 px | 2/2 PASS |
| MVS Turbo | PASS: 5 px | PASS: 8 px | 2/2 PASS |

DM: 50,623 active frames, 17 over-tolerance frames, no recorded bad VRAM
resumes. Normal: 27,164 active frames; the specific DM floor metric is not
applicable. These are native outcomes, not a complete roster/campaign,
attack, audio or physical hardware qualification.

The Fuuma AES Turbo match ended in a native DM Time Over draw. Its actual
state-9/result-7/players-0 Continue prompt was incorrectly rejected by the
earlier parser. The corrected parser requires the explicit native draw
and consistent same-frame phase marker; the preserved log now passes
lifecycle only and still fails the independent floor check. The draw is
not an accepted Continue or qualified campaign by itself.

Five additional MVS scenarios passed: Janne versus Fuuma, both modes and
speeds, and Janne solo DM Turbo Continue (native loss, accepted Continue,
second full-life fight and native win handoff). The two DM versus cases
peaked at 8 and 6 px; Continue peaked at 6 px. Together, 18/21 combined
scenarios passed (22 naturally completed matches, 34 rounds and 104,624
active frames in the 21 scenarios). The three AES DM raster failures
remain. This is a targeted sample, not the complete 3,344-case natural
matrix.

## Transition diagnostics

The first standard-layout run repeated all 44 critical-context MVS handoffs
with native bank proof and no resets or exceptions. The 12 px Standard
`0x15 -> 0x19` and 28 px Turbo `0x19 -> 0x17` faults recur at exactly
the corresponding C32 frames. Every entry's numeric measurements and
bank-event rows match that C32 run. Thus the faults are not exclusive to
the C32 sprite layout; their cause remains unproven.

The complete six-walk exhaustive matrix per speed additionally passed
all 128 directed handoffs (64/64 Standard, 64/64 Turbo), including
self-transitions, with native bank proof; floor peaks were 8 and 5 px.
Compared with the earlier C32 exhaustive run, all observed bank-event
rows and every entry's floor peak, bad-frame and latency-peak counts
agree. Three of the 140 fight entries differ slightly in interrupt,
sample, write or resume counts; these are recorded, not claimed to be
identical execution. The full matrix with the enhanced probe also finished independently: all
172 handoffs (188 observed entries) completed with verified bank writes,
no reset or native exception, and the same two inherited one-frame raster
failures. Across all 188 matched standard/C32 entries, only the three
exhaustive-route diagnostic-count differences noted above remain; all
peak floor and peak latency values agree. The combined MVS gate is FAIL.

The read-only transition probe additionally observes interrupted SR,
sampling line and pair step, all level-2 writes to the sampled floor
address, the last such writer and the initial subsequent mainline VRAM
access. These diagnostics do not relax existing acceptance criteria or
identify a safe game-code correction by themselves. In the enhanced
Turbo critical replay, all 11 over-tolerance scanline samples saw zero
level-2 writes to the floor address. The stale X remained unchanged as
the expected X advanced; the last sample observed a subsequent mainline
VRAM read. Both over-tolerance samples in the Standard critical replay
also saw zero level-2 writes to the floor address, and the first subsequent
mainline access was a data write with the VRAM address already selected.
This argues against simply enabling unclassified floor writes:
the existing protective skip was introduced to avoid corrupting
foreground/decor sprite data. A stage-local correction needs independent
proof of the VRAM transaction state and preserved timing.

## Controlled graphical baseline

All 32 default stage/profile/speed cases passed. Every case measured 1,021
active frames and produced three screenshots, three VRAM checkpoints and
three decoded checkpoint files (96 of each). Across 32,672 measured
frames and 1,259,890 floor samples, there were no over-8-pixel frames,
invalid A6, out-of-table writes, bad VRAM resumes, reserved palette writes
or resets.

| Profile/speed | Passed | Peak floor | Maximum ACK-to-write cycles |
| --- | ---: | ---: | ---: |
| AES Standard | 8/8 | 8 px | 1,078 |
| AES Turbo | 8/8 | 7 px | 1,078 |
| MVS Standard | 8/8 | 8 px | 1,078 |
| MVS Turbo | 8/8 | 8 px | 1,058 |

The new strict CLI comparison of the baseline **with itself** returned
PASS, with all 288 checkpoint files verified, zero changed PNGs/VRAM
checkpoints and zero regression flags. This establishes that the saved
reference and strict comparator work; it is not an independent candidate
run or clearance of the already reproduced long-fight and transition
faults.

## Strict graphical release gate

The existing controlled arena bench captures screenshots, VRAM and decoded
checkpoints at three fixed times per stage, not just pass/fail counters.
Run the entire eight-stage, two-speed, two-profile matrix on each ROM:

```sh
python tools/mame/test_arena_matrix.py run --mame /path/to/mame \
  --rom /private/baseline --bios /private/bios --output /private/baseline-arena
python tools/mame/test_arena_matrix.py run --mame /path/to/mame \
  --rom /private/candidate --bios /private/bios --output /private/candidate-arena
python tools/mame/test_arena_matrix.py compare --strict-release \
  --baseline /private/baseline-arena --candidate /private/candidate-arena \
  --output /private/visual-comparison.json
```

The strict comparison requires all 32 default cells, compatible runtime
and observer fingerprints, complete observations, no outstanding candidate
assertion failure and no increases in floor/graphics or latency metrics.
It verifies the captured files against their SHA-256 values; missing or
changed files invalidate the evidence. Changed PNG or VRAM checkpoint
content blocks automatic release and is listed by filename and both
hashes for independent review. An intentional graphical fix may change
a screenshot; such a difference is not automatically a new bug, but
must be independently reviewed. The regular comparison remains useful
for investigating improvements against known-failing baselines.

The arena check is not sufficient alone: require the complete directed
and critical MVS paths and the full-life gameplay gate on the exact
standard and C32 variants, without increasing interrupt latency. No
candidate exists in this update. Do not waive a long-fight or transition
failure on the strength of the short arena checkpoint results.


## Verification and release status

The 91 targeted ROM-free test methods passed locally, including positive
and negative controls for the graphical comparator, the native DM draw
observer and directed raster/bank gates. The actual graphical reference
and native gameplay evidence are retained privately by the project owner.
An initial enhanced-probe attempt was stopped for observer overhead;
the optimized diagnostic probe's subsequent complete run is the retained
qualification. No modified game ROM, patch archive, patcher or graphics
asset is published. The scope of this change is test tooling and English
documentation; the existing faults remain release blockers.

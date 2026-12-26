# MAME arena background and raster assertions

## Reproducible arena matrix (compact IPS sets)

Use a freshly reconstructed `OUT` directory for each build, the same MAME executable and the same BIOS archives. The benchmark uses the real decor and raster probes (`test_modes.py`, `bgcheck.lua`, `raster_detail.lua`), exactly one uninterrupted run per combination. The default matrix is 32 profiles: all arenas `0x15`–`0x1C`, AES/UniBIOS 4.0 and MVS/Europe, Standard and Turbo. The pan starts at frame 2300 and has 1,021 active frames. `--start`, `--system`, `--speed` and `--stage` may select extra starts or a smaller targeted matrix; use identical selections for the baseline and candidate. A partial selection is explicitly not the default full matrix.

```sh
python3 tools/mame/test_arena_matrix.py run --mame mame --rom /path/to/old/OUT --bios /path/to/bios --output /tmp/whpr-before
python3 tools/mame/test_arena_matrix.py run --mame mame --rom /path/to/new/OUT --bios /path/to/bios --output /tmp/whpr-after
python3 tools/mame/test_arena_matrix.py compare --baseline /tmp/whpr-before --candidate /tmp/whpr-after --output /tmp/whpr-comparison.json
python3 -m unittest discover -s tools/mame -p test_arena_matrix_results.py
```

Outputs must be new paths; the runner never overwrites a previous run. A `run` returns 0 when all assertions pass, 1 for a complete measured failure, and 2 for incomplete/error evidence. The raw floor and decor metrics, timing/VRAM/palette markers, screenshots, memory snapshots and trace files remain available per case. Complete measured failures are not discarded. The comparator rejects missing, duplicate, contradictory or incomplete results, or differing MAME executable, BIOS, and probe hashes. Changes in peak floor error (even within the existing 8 px limit), count of frames over 8 px, writes outside the floor table, unsafe VRAM resume, reserved palette writes, late foreground, trap errors, offscreen writes, invalid A6, resets, increased measured maximum acknowledgement-to-write latency, changes in the reported raster timer reload, or reduced measured frame coverage are regressions. It also reports all other metric differences and checkpoint SHA-256 matches; a differing screenshot alone does not establish a visual defect because fighter state or camera position may have diverged. A comparison returns 1 for a regression, 2 for an invalid/incomparable report, 0 for no measured regression. A regression-free comparison is not equivalent to every baseline profile passing or to a guarantee of zero bugs on hardware.

## Probe correction, 6 December 2026

The probe now requires floor measurements on at least **900 distinct active
frames** within the 1,021-frame background replay. This uses the background
probe's existing coverage requirement. Previously a single clean coordinate,
or hundreds of coordinates from one frame, could produce `RASTER_FLOOR_RESULT
PASS` while the background probe counted a longer fight independently.

`RASTER_COVERAGE` records `measured_frames` and `unmeasured_samples`. The latter
counts a pending coordinate for which no observation on the next scanline was
obtained, including one still pending at shutdown. These coordinates are not
treated as zero-error samples. They remain outside the reported `max_px`, so
the measured maximum is not a bound on every rendered line. The counter is
diagnostic; it does not by itself establish a displacement or a game defect.

The Python runner requires one complete floor result and one consistent raster
probe result for the requested stage. Missing fields, duplicated markers,
impossible counters, a reset or probe failure accompanying a floor PASS, and
insufficient measured-frame coverage are rejected. A Lua error also prevents
acceptance. The original 8-pixel measured-error limit and the rejection of
outside-table writes are retained.

Reproduce the ROM-free checks from the repository root:

```sh
python3 tools/mame/test_mode_results.py
python3 tools/mame/test_raster_probe.py
python3 tools/build/audit_release.py
```

The second command requires the Lua 5.4 shared library (`liblua5.4-0` on Debian
and Ubuntu). It executes the actual Lua probe with an in-memory host: 0, 1,
899 and 900 measured frames; repeated measurements within one frame; displaced
floor coordinates; outside-table writes; resets; and unmeasured scanline gaps.
It tests the observer and its verdict, **not MAME, the game or hardware**.
The Python parser tests run on Linux and Windows CI; the Lua probe tests also
run on Linux CI.

The published IPS kit and ROM code are unchanged by this correction. The
historical game measurements below were not replayed on 6 December: the WHP
and WH2 inputs were unavailable in that session. Their aggregate sample counts
do not establish the newly required measured-frame coverage. A fresh AES/MVS
run is required before assigning current pass counts.

## Recorded arena replay, 5 December 2026

ROM from published WHPR_IPS.zip on main (720e295). MAME 0.276, AES with UniBIOS 4.0, MVS with the Europe BIOS.

The background replay measures frames in the intended active fight. The raster probe checks floor X against the game table at consecutive raster IRQs. The older base-to-raster timing count is retained for diagnosis. A floor assertion fails on a measured displacement above 8 px, a raster write sourced outside the floor table, or a failed raster probe. The probe also reports mismatched VRAM address restoration independently.

| Arena | System | Active frames | Samples | Max floor error | Frames > 8 px | Outside-table writes | D / E | VRAM resume errors |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 0x15 | AES | 1021 | 34929 | 15 px | 12 | 9 | 20 / 0 | 0 |
| 0x15 | MVS | 1021 | 31710 | 37 px | 17 | 22 | 43 / 0 | 0 |
| 0x16 | AES | 1021 | 32637 | 12 px | 3 | 14 | 12 / 0 | 0 |
| 0x16 | MVS | 1021 | 32338 | 32 px | 42 | 30 | 28 / 0 | 0 |
| 0x17 | AES | 1021 | 33899 | 12 px | 1 | 3 | 0 / 0 | 0 |
| 0x17 | MVS | 1021 | 33596 | 16 px | 32 | 0 | 0 / 0 | 0 |
| 0x18 | AES | 1021 | 34515 | 13 px | 7 | 7 | 0 / 0 | 0 |
| 0x18 | MVS | 1021 | 31396 | 15 px | 60 | 17 | 0 / 0 | 0 |
| 0x19 | AES | 1021 | 37604 | 12 px | 2 | 61 | 0 / 62 | 0 |
| 0x19 | MVS | 1021 | 33282 | 17 px | 60 | 24 | 0 / 28 | 0 |
| 0x1a | AES | 1021 | 34858 | 17 px | 2 | 0 | 0 / 0 | 0 |
| 0x1a | MVS | 1021 | 31639 | 13 px | 36 | 27 | 0 / 0 | 0 |
| 0x1b | AES | 1021 | 34960 | 10 px | 1 | 4 | 0 / 0 | 0 |
| 0x1b | MVS | 1021 | 32557 | 13 px | 38 | 1 | 0 / 0 | 0 |
| 0x1c | AES | 1021 | 34192 | 0 px | 0 | 0 | 0 / 0 | 0 |
| 0x1c | MVS | 1021 | 34026 | 0 px | 0 | 12 | 0 / 0 | 0 |

The background assertions pass in 10/16 runs. The direct floor assertion passes in 1/16 runs. D and E count writes moving a visible foreground or hazard sprite chain head during the scanline window. The separate active sprite list and physical output were outside this replay.

From the repository root, run python3 tools/mame/test_modes.py --background with the patcher output as --hashpath and with both the output and the BIOS folder on --rompath, separated by a semicolon. Add --system neogeo --bios euro for MVS.

## Stage-local threshold restore after Continue

For the Jungle HUD raster release, the diagnostic runs the established
accelerated Continue route with the pre-existing stage-selection latch:
Jungle first, then Exploding Spike. It observes the actual RAM word and
opcode at each active IRQ2/VBlank. It does not write the bank, interrupt
state or classifier threshold. Expected markers are `WHPR_RESULT
continue_solo PASS`, `CONTINUE_CLOCK_RESULT PASS` and `THRESHOLD_RESULT PASS`
with nonzero observations for both stages and zero invalid accesses.

From the repository root, using the reconstructed current kit:

```sh
WHPR_FORCE_ROUTE=1 WHPR_EXPECT_THRESHOLD=E9CC \
WHPR_THRESHOLD_LOG=/tmp/whpr-threshold.tsv WHPR_HW_CASE=continue_solo \
WHPR_DECOR_SPEED=turbo DRIVE_SCRIPT="$PWD/tools/mame/jungle_threshold_transition.lua" \
mame neogeo -bios euro whpdm -hashpath /path/to/OUT \
  -rompath '/path/to/OUT;/path/to/bios' -noreadconfig -noautosave \
  -skip_gameinfo -video none -sound none -nothrottle -seconds_to_run 140 \
  -autoboot_script "$PWD/tools/mame/drive.lua"
```

For AES use `aes -bios unibios40 -cart whpdm` instead of
`neogeo -bios euro whpdm`. This is a monitored emulator diagnostic, not a
claim of natural-round or original hardware qualification.


## Stage-local SCB2 classifier restore after Continue

The SCB2 update extends the threshold check to the RAM jump pointer and
live bank mapping. It observes the actual `JMP` opcode/pointer, threshold,
selector-4 ROM signatures and install writes while RASOK=0. The existing
forced route latch selects Jungle first and Exploding Spike second. Run
from the repository root with the current reconstructed `OUT`:

```sh
WHPR_FORCE_ROUTE=1 WHPR_EXPECT_THRESHOLD=E9CC WHPR_EXPECT_CLASSIFIER=2FFEE8 \
WHPR_THRESHOLD_LOG=/tmp/whpr-scb2.tsv WHPR_HW_CASE=continue_solo \
WHPR_DECOR_SPEED=turbo DRIVE_SCRIPT="$PWD/tools/mame/jungle_scb2_transition.lua" \
mame neogeo -bios euro whpdm -hashpath /path/to/OUT \
  -rompath '/path/to/OUT;/path/to/bios' -noreadconfig -noautosave \
  -skip_gameinfo -video none -sound none -nothrottle -seconds_to_run 140 \
  -autoboot_delay 0 -autoboot_script "$PWD/tools/mame/drive.lua"
```

For AES use `aes -bios unibios40 -cart whpdm`. Require `BANK_RESULT PASS`,
`THRESHOLD_RESULT PASS`, `CONTINUE_CLOCK_RESULT PASS` and
`WHPR_RESULT continue_solo PASS`. No bank or raster state is forced by the
observer. The direct mapped-ROM observations qualify the emulated ROM
window even on MVS where the bank-register tap returned zero writes.



## Mandatory matched visual release comparison

For changes to the game, preserve a baseline with the exact current
standard and C32 payloads and rerun the entire 32-case controlled arena
grid with the same MAME executable, BIOS, scripts and fixture settings.
Use `tools/mame/test_arena_matrix.py compare --strict-release` to require
complete coverage, passing candidate assertions, unchanged or improved
numeric graphics/latency metrics, existing checkpoint files matching
their reported hashes and no unreviewed PNG or VRAM checkpoint changes.
A changed screenshot is a review requirement rather than proof of a bug.
The [standard baseline](MAME_STANDARD_VISUAL_BASELINE_2026-12-26.md) includes
commands and native full-life results. Short controlled arena passes do
not override transition or long-fight raster failures.

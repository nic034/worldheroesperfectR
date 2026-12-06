# MAME arena background and raster assertions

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

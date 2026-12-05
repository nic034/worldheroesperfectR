# Title hardware qualification — preliminary audit

Scope: title.s and existing title/start/release tests. This branch is instrumentation only. No ROM, IPS kit or main branch modification. Do not label the title hardware-qualified.

## References

- https://wiki.neogeodev.org/index.php/VRAM
- https://wiki.neogeodev.org/index.php/68k_instructions_timings
- https://wiki.neogeodev.org/index.php/Display_timing
- https://wiki.neogeodev.org/index.php/Palette_RAM
- https://wiki.neogeodev.org/index.php/Sprites_per_line_limit
- https://wiki.neogeodev.org/index.php/Bankswitching
- https://github.com/mamedev/mame/blob/master/src/mame/snk/neogeo_spr.cpp
- https://docs.mamedev.org/luascript/ref-mem.html
- https://docs.mamedev.org/luascript/ref-devices.html

## Findings

| ID | Priority | Finding | Evidence |
| --- | --- | --- | --- |
| T01 | P0 | VRAM address-to-read delay is not guaranteed | Consecutive address write and read at TITLE_AGE_SLOT; hardware requires 16 cycles. Also inspect SCB3 read and data-to-address pairs. |
| T02 | P0 | Full VBlank budget exceeded by inner tile loop | Conservative nominal minimum 110 cycles per tile times 280 = 30800, versus 30720 NTSC VBlank cycles; excludes all outer work. No bus-level trace yet. |
| T03 | P1 | Palette snow risk | 48 redundant palette word writes per invocation; visible-display accesses can corrupt displayed pixels on real hardware. |
| T04 | P1 | IRQ delay | SR IPL=7 for banked work; timing and pending interrupt behavior need measurement, not inferred from acknowledgement counts. |
| T05 | P1 | Sprite priority risk | Twenty logo strips at indices 355–374 can be clipped by the 96-sprite scanline limit. Snapshot model includes sprite 0, chaining and offscreen X strips. Actual dynamic saturation unmeasured. |
| T06 | P1 | State ownership | Timer in sprite 355 unused tile word; original code can reuse SCB slots. Need entry/exit/reentry and reset traces. |
| T07 | P1 | Global video state | Palette bank ownership, VRAM address/modulo side effects and downstream original code assumptions remain unproven. |
| T08 | P2 | Animation cadence | 128-frame recurring sweep is approximately 2.16 s at NTSC rate, not five seconds; verify intended visual behavior before changing. |
| T09 | P1 | Banking restore assumption | Trampoline restores bank 0 rather than a saved bank; confirm caller invariants at both hooks and every platform. |
| T10 | P1 | Existing tests can miss hardware-only failures | Exact SCB checks mirror the implementation and do not prove pixels, LSPC bus acceptance or timing. |

### Nominal cycle estimate

For the common tile path, use lower bounds for conditional branches (8 cycles)
and DBRA (10). The sequence of minimum instruction costs is
4+8+4+8+4+8+12+4+8+8+8+16+4+4+10 = 110.
The alternate indexed attribute path includes additional work; hidden-tile path
also has additional work. This is a conservative instruction-count estimate,
not an electrical measurement, and excludes wait states, outer loop, palettes,
entry/exit overhead and interrupts.

## Run

Use the repository release reconstruction and BIOS setup documented in
tools/mame/test_release_logo.py. Run drive.lua with environment variables:

- OUT: absolute existing evidence directory
- DRIVE_SCRIPT: absolute path to tools/mame/trace_title_bus.lua
- WHPR_TRACE_FRAMES: default 8000
- WHPR_CAPTURE_ALL: set to 1 for PNG snapshots; expect large output.

Use a distinct clean output directory for each system, BIOS, ROM hash and run.
Retain the MAME log and require TITLE_BUS_TRACE_COMPLETE, no Lua errors, and
all three TSVs. Run:

    python tools/mame/analyze_title_trace.py --selftest
    python tools/mame/analyze_title_trace.py /path/to/evidence

The analyzer returns nonzero on suspicious or missing evidence. A success is
explicitly not hardware certification. Frame-end snapshots cannot detect all
mid-frame updates, MAME tap timestamps may share CPU execution-slice timestamps,
and an IRQ acknowledgement does not prove that no interrupt was missed.
Palette-outside-VBlank flags include horizontal blank and are diagnostic.
A nonzero sprite height at exit may be legitimate immediate stock sprite reuse;
inspect tiles and captures before classifying a failure.

## Local verification performed

Python syntax compilation and eight synthetic unit assertions succeeded.
A generated 257-frame fixture (256 active frames + one exit) passed the trace
checks; a saturation fixture flagged 256 affected frame/line pairs when tested
on one line, and an empty fixture was rejected. These fixtures are artificial,
not captured from WHPR. MAME, physical consoles and MiSTer RTL were not run.
The GitHub connector can inspect and publish repository files but is not a
runtime for the ROM. No push workflow run was returned for commit 735eda3.

## Required next qualification

- Compare unmodified release to a candidate that reduces repeated writes and
  guarantees VRAM access spacing without changing approved artwork.
- Establish actual instruction/bus timing using an instrumented core or RTL.
- Run cold boot, attract cycling, START at every age, reset, NORMAL and
  Deathmatch, on AES/MVS with stock BIOS and UniBIOS. Compare full frames.
- Validate palette bank ownership, stock sprite reuse, IRQ pending/ack and
  original bank context; use separate reports for Geolith and MiSTer.
- Hardware acceptance: AES/MVS and applicable NeoSD, Darksoft and BackBit
  platforms. Never infer one platform's acceptance from another platform's run.

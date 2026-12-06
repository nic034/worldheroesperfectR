# Hardware compatibility and silent-failure bench

This bench checks WHPR's **compact 8 MiB program contract** and the integrity
of its observations. It combines read-only bus monitoring, existing game
scenarios, an accelerated Continue route, and intentional faults executed by
an original diagnostic cartridge. A successful MAME run is not physical AES,
MVS, NeoSD, BackBit, Darksoft or MiSTer qualification.

The runtime API reference is **MAME 0.276**. Python tests require Python 3.9 or
newer. The ROM-free Lua tests additionally require the Lua 5.4 shared library
(`liblua5.4-0` on Ubuntu). User-supplied BIOS files are needed for actual MAME
execution; no BIOS or commercial game data is included in the diagnostic.

Recorded validation: [16 actual AES/MVS sensor controls and 92 local tests,
6 December 2026](HARDWARE_BENCH_RESULTS_2026-12-06.md). Game and physical
qualification are recorded separately.

## Run the bench

### Validate the sensors without WHP or WH2

From the repository root, with MAME on PATH and BIOS archives in `bios`:

```sh
python tools/mame/hardware_bench.py selftest --bios-dir bios --output work/hardware-controls
```

The defaults are AES with UniBIOS 4.0 and MVS with the Europe BIOS. Override
them explicitly when testing another BIOS:

```sh
python tools/mame/hardware_bench.py selftest --mame /path/to/mame --bios-dir bios --profile aes:unibios40 --profile neogeo:euro --repeat 3 --output work/hardware-controls-repeat
```

Each output directory must be new. This prevents a previous successful trace
from being reused accidentally. Each run also receives a unique session ID.
The original diagnostic program is generated locally and has a signature that
the Lua driver checks before redirecting the 68000. It is not a distributable
replacement for WHPR and does not exercise a normal game boot. On MVS, the
fixture explicitly selects its cartridge slot before observation begins.

### Exercise the reconstructed game

Reconstruct the published set with the existing patcher and your original
`WHP.zip`; see [installation](../patches/README.md). The published patcher does
not require a separate WH2 input. WH2 is needed for a source rebuild.

Keep `whpdm.zip` and its matching `neogeo.xml` in `OUT`, then run:

```sh
python tools/mame/hardware_bench.py run --rompath "OUT;bios" --hashpath OUT --output work/hardware-game
```

This first executes the complete synthetic sensor controls with the same
MAME executable, BIOS search path and profiles. A failing control blocks game
qualification. The default game selection is `normal`, `deathmatch`,
`two_players`, `continue_solo`, and `continue_versus`.

For all **38 existing scenarios plus the two Continue paths**, repeated three
times per profile:

```sh
python tools/mame/hardware_bench.py run --rompath "OUT;bios" --hashpath OUT --all --repeat 3 --timeout 300 --output work/hardware-full
```

Use repeatable targeted cases when diagnosing a particular problem:

```sh
python tools/mame/hardware_bench.py run --rompath "OUT;bios" --hashpath OUT --case continue_solo --case continue_versus --repeat 10 --output work/hardware-continue
```

`--timeout` is a real-time limit per subprocess. A timeout is recorded as
incomplete evidence. Each repetition uses a fresh process and temporary MAME
working directory/NVRAM. There are **no automatic retries that replace a
failure**. These repetitions test emulator cold starts, not electrical power
cycling of a console or cartridge.

The standalone `tools/mame/test_modes.py` interface remains available. The
new hardware runner passes extra environment values to it and obtains the
actual subprocess command and exit status; it retains the existing gameplay
assertions rather than replacing them with bus monitoring.

## What is monitored

The observer is enabled by `WHPR_HW_TRACE` in `drive.lua`. Its taps return no
replacement value and never write game memory. The scenario and observer are
separate: some pre-existing scenarios prepare RAM, and the Continue scenario
explicitly accelerates a defeat.

| Code | Observation and interpretation |
|---|---|
| `BANK_PORT_ALIAS` | CPU write anywhere in `0x200000–0x2FFFFF` other than the canonical WHPR selector word at `0x2FFFF0`. Some cartridge decoding can latch these writes even when standard MAME ignores them. |
| `BANK_BYTE` | Bank write using one byte lane rather than WHPR's word contract. An odd byte is not universally illegal Neo Geo hardware; this is a project portability requirement. |
| `BANK_RANGE` | Requested selector outside `0..6` for the compact 8 MiB program, even if MAME falls back to another bank. |
| `BANK_IRQ_ACTIVE` | Bank 1 requested with active DM state, raster permission and insufficient 68000 interrupt masking. This targets the transition hazard around the mode selector. |
| `VRAM_BYTE` | Byte-lane transfer to an LSPC video register. Both lanes are examined, including a write that MAME ignores. |
| `WATCHDOG_GAP` | No valid low-lane watchdog recharge for over the 100 ms software budget. The maximum measured gap and last kick context are retained. |
| `UNEXPECTED_RESET` | Machine reset after the observation is armed. The callback alone does not identify its cause. |
| `VRAM_MIRROR` | Noncanonical LSPC register mirror. **Review indicator**, not proof of an invalid physical access. |
| `PALETTE_ACTIVE_ACCESS` | Palette write during the derived active display interval. **Review indicator**, not proof of visible snow or a wrong colour. |
| `TAP_GAP`, `OBSERVER_ERROR`, `TRACE_OVERFLOW` | Observation continuity or integrity is not established. These prevent qualification. |

The watchdog recognises the low byte of a word write and mirrored addresses.
A read or a write of only the high byte does not count as a recharge. SNK's
100 ms software recommendation and MAME's MVS timer value of
`3244030 / 24000000` seconds are recorded separately. **MAME 0.276's AES model
does not instantiate that watchdog**, so the observer's gap detection is
essential there. Its gap event does not pretend that an AES reset occurred.

MVS runs retain MAME's `error.log` for causal messages such as
`watchdog_fired: reset issued`. AES runs retain the normal emulator log and
the bus trace without enabling `-log`: the unmapped AES watchdog writes in
0.276 can otherwise create hundreds of megabytes of irrelevant logging.

Each detailed event includes emulated time, frame, PC, SR, DMACT, RASOK, game
phase/stage and derived beam position. Byte values are normalised using the
actual active lane; MAME can supply a duplicated byte and an even callback
address for an odd-byte access.

MAME 0.276 does not expose `screen:vpos()`/`hpos()` through this Lua API.
Coordinates are derived from `time_until_pos` and the screen periods. These
coordinates do not establish cycle-accurate VRAM access latency. Existing
raster probes have their own coordinate conventions and must not silently be
treated as interchangeable with this observer's coordinates.

## Evidence and verdicts

`report.json` is the complete machine-readable report; `report.md` is its
index. Every run has its own `result.json`, `trace.jsonl` and emulator log.
The report records emulator version/binary SHA-256, source hashes, available
BIOS archive hashes, profile, session and repetition. Game runs additionally
record the input set, software list and concatenated program hashes.

The JSONL protocol has a versioned header, an arm event, sequentially numbered
events and heartbeats, and a final footer. Up to 16 detailed occurrences per
event code are kept while the total occurrence count remains exact. A global
trace limit is explicit. Frame/time progression, counts, session identity,
duplicate JSON keys, truncation, missing heartbeats and emulator termination
are checked independently of any printed `PASS` marker.

| Verdict | Meaning |
|---|---|
| `PASS` | Complete observation, required activity, no contract violation or unresolved indicator, and successful scenario assertions. Limited to the measured run. |
| `FAIL` | A contract violation or a scenario assertion failed. In a negative control, the expected violation is instead required for the **control** to pass. |
| `NOT_OBSERVED` | Complete trace, but required activity or observation duration was not reached. |
| `INCOMPLETE` | Trace/runtime/instrumentation integrity is insufficient; no successful qualification. |
| `REVIEW` | A recorded indicator requires examination; it is not presented as a proven hardware failure. |

Exit code is 0 only for a completely successful selected suite, 1 for a
failure/review, and 2 for incomplete or unobserved qualification. A previous
failure stays recorded if a later run becomes incomplete. An observation can
retain both concrete violations and an integrity error, even when its verdict
is `INCOMPLETE`.

Basic coverage requires at least 120 distinct observed frames, bank writes,
actual VRAM data writes, and valid watchdog recharges. A stream of interrupt
acknowledgements alone is not VRAM data coverage. Continue cases also require
DM combat frames, Continue frames and two mode entries.

In the MVS reset and watchdog-starvation **synthetic controls**, the expected
outcome includes the BIOS changing its memory mapping after the reset. The
observation correctly stays `INCOMPLETE`. Only the control can pass, and only
if the expected reset/fault is seen, every mapping-gap detail follows that
reset, every reason is `write_mapping_changed`, all such details are retained,
and there is no other integrity or coverage error. This explicit fixture
expectation never makes an incomplete game observation pass.

The observer installs its taps at frame 400 and arms at frame 500 by default.
It **does not qualify the earlier boot interval**. Use the existing
[startup/title bench](STARTUP_LOGO_VALIDATION.md) for that separate scope.
Source files are hashed at suite entry and checked again after every run;
editing the bench while it runs invalidates its observation.

### Continue and palette evidence

The new scenario requires this ordered route:

1. First character cursor and mode entry, followed by the selector's return
   to bank 0 and an active DM combat.
2. At least 120 combat frames, then the documented accelerated-defeat setup
   already used by `crom_deathmatch.lua`.
3. An actual Continue state with DM active. Start is sent only after this is
   observed.
4. A new character cursor, a new mode entry, its return to bank 0, and 120
   consecutive active frames of the second combat.

Leftover combat variables do not substitute for the second selector exit.
The versus variant must actually reach the same route; a different game flow
does not count as a successful Continue test. The defeat is explicitly marked
as accelerated, not natural play. FIX map and active palette dumps plus PNGs
are captured at the first mode selector, Continue screen and second selector.
They help investigate [issue #7](https://github.com/nic034/worldheroesperfectR/issues/7),
but there is no approved colour reference in this test, so they do not prove
that the dark text or corrupt background is fixed.

## Tests and remaining physical work

```sh
python tools/build/audit_release.py --report work/release-audit.json
python tools/mame/test_raster_probe.py
python tools/mame/test_hardware_watch.py
python tools/mame/test_hardware_continue.py
```

The Python evidence/fixture tests run in the existing Windows/Linux,
Python 3.9/3.12 CI matrix. Linux additionally executes the real Lua probes
with an in-memory host. Those tests inject malformed traces, missing callbacks,
wrong byte lanes, mapping changes, resets and file errors. They exercise the
detector, not an emulated game or a physical motherboard.

Physical qualification must record the exact program hash, motherboard
revision, BIOS, cartridge/loader and firmware, video standard, and whether the
run began from power-on or reset. Keep the same scenario labels as the MAME
report, with video showing the failure and its preceding transition.

| Physical check | Minimum evidence to retain |
|---|---|
| Repeated cold boot and reset | Board/BIOS/cart revision, program hash, run count and each failure; no replacement of failed runs. |
| Both modes and all eight DM arenas | Captures at title, selector, intro, combat and result; stable camera/player positions for raster comparison. |
| Continue solo and versus | Entire transition through character and mode selection into the next fight, including FIX text and palettes. |
| Watchdog/IRQ suspect | Reset timing and, where available, reset/kick bus capture; separate measured electrical signals from emulator inference. |
| Banking suspect | Selector address, byte lanes/data and mapped execution context; compare cold start and warm reset for each cart implementation. |
| Video timing and sprite pressure | Hardware/FPGA capture at matching scenes; MAME's accepted writes alone cannot certify LSPC latency or scanline limits. |

Not covered as physical proofs: electrical timing, cartridge wait states,
PAL motherboard behaviour, overclocking, exact VRAM read/write spacing,
per-scanline sprite limits, analogue palette noise, or every sound/exception
path. Existing bank-window, title, raster, trap and audio tests remain useful
and complementary. They do not remove these limits.

## Primary references

- [SNK Neo Geo hardware specification](https://www.neogeodev.org/NG.pdf):
  Hardware 5–10, interrupt acknowledgement, watchdog refresh and LSPC accesses.
- [MAME 0.276 Neo Geo driver](https://github.com/mamedev/mame/blob/mame0276/src/mame/neogeo/neogeo.cpp):
  standard bank selection, mirrored watchdog map, AES/MVS configuration.
- [MAME 0.276 video implementation](https://github.com/mamedev/mame/blob/mame0276/src/mame/neogeo/neogeo_v.cpp)
  and [sprite implementation](https://github.com/mamedev/mame/blob/mame0276/src/mame/neogeo/neogeo_spr.cpp).
- [NeoGeo development wiki: bankswitching](https://wiki.neogeodev.org/index.php/Bankswitching),
  [memory-mapped registers](https://wiki.neogeodev.org/index.php/Memory_mapped_registers),
  [VRAM](https://wiki.neogeodev.org/index.php/VRAM),
  [watchdog](https://wiki.neogeodev.org/index.php/Watchdog).
- [MAME Lua memory API](https://docs.mamedev.org/luascript/ref-mem.html).
  The online documentation tracks newer versions; actual 0.276 runs are needed
  to verify API availability and lifetime behaviour.

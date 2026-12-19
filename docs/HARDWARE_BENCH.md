# Hardware compatibility and silent-failure bench

This bench checks WHPR's **compact 8 MiB program contract** and the integrity
of its observations. It combines read-only bus monitoring, existing game
scenarios, an accelerated Continue route, and intentional faults executed by
an original diagnostic cartridge. A successful MAME run is not physical AES,
MVS, NeoSD, BackBit, Darksoft or MiSTer qualification.

The native exception backend currently requires **MAME 0.276**, including its
debugger build. The runner enables `-debug -debugger none` automatically. An
unsupported version or unavailable debugger produces incomplete evidence;
exception observation is never silently disabled. Python tests require Python 3.9 or
newer. The ROM-free Lua tests additionally require the Lua 5.4 shared library
(`liblua5.4-0` on Ubuntu). User-supplied BIOS files are needed for actual MAME
execution; no BIOS or commercial game data is included in the diagnostic.

The [first validation](HARDWARE_BENCH_RESULTS_2026-12-06.md) records the original
16 controls and 92 tests. The expanded bench adds native exceptions, actual
ROM-window samples and protected runtime inputs. The [v2 results](HARDWARE_BENCH_V2_RESULTS_2026-12-06.md)
retain the 42/44 initial result and four successful targeted runs after the
mapping-evidence correction, plus 164 local tests after the host Windows correction. Game and physical
qualification are always recorded separately. For console testing, use the
[field procedure](HARDWARE_FIELD_TEST.md).

## Run the bench

### Validate the sensors without WHP or WH2

From the repository root, with MAME on PATH and BIOS archives in `bios`:

```sh
python tools/mame/hardware_bench.py selftest --bios-dir bios --output work/hardware-controls
```

The defaults are **26 controls per profile**, AES with UniBIOS 4.0 and MVS with
the Europe BIOS, for **52 executions**. Supply `aes.zip` and `neogeo.zip`.
The runner requires ZIP archives. Override the defaults when testing another BIOS.

```sh
python tools/mame/hardware_bench.py selftest --mame /path/to/mame --bios-dir bios --profile aes:unibios40 --profile neogeo:euro --repeat 3 --output work/hardware-controls-repeat
```

Each output directory must be new. This prevents a previous successful trace
from being reused accidentally. Each run also receives a unique session ID.
The original diagnostic program is generated locally and has a signature that
the Lua driver checks before redirecting the 68000. It is not a distributable
replacement for WHPR and does not exercise a normal game boot. On MVS, the
fixture explicitly selects its cartridge slot before observation begins.
The early-exception control prepares that slot earlier to exercise the
startup observer. ROM corruption controls use declared emulator-only writes
to the original synthetic ROM and restore the changed word. They never claim
that a 68000 instruction wrote to physical ROM.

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

### Fixed input identity

Before execution, the runner copies the chosen cartridge ZIP, BIOS ZIPs,
software list and program reference into a new closed runtime directory.
Only that directory is passed to MAME. Adding a different BIOS to an external
search directory cannot change a later repetition's input.

Before running the sensors or the game, `run` checks the size, CRC32 and SHA-1
of each ROM declared for `whpdm` against the staged ZIP. It also checks the
compact P1/P2 load offsets and word order, then verifies that the sampled
program reference comes from those same ROM bytes. A stale XML or altered ROM
stops qualification and identifies the affected chip.

Before and after every execution, SHA-256 checks reread the entire emulator,
original assets and runtime copies. The check also tracks configured paths,
resolved symlink targets and unexpected files/directories in the runtime.
A changed, deleted or unreadable input invalidates the run and blocks the
remaining executions. Source changes during the suite also invalidate the
observations. Checks at execution boundaries do not prove the absence of a
temporary change fully restored between checks. Host shared libraries are not
included in the executable fingerprint.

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
| `BANK_WINDOW_MISMATCH` | Seven sampled words identify a different bank from the canonical request, or identify none of the seven reference banks. The reference signatures must be unique. |
| `FIXED_WINDOW_MISMATCH` | A sampled fixed-ROM word differs from the reference; the BIOS/cart vector overlay is excluded. |
| `VRAM_BYTE` | Byte-lane transfer to an LSPC video register. Both lanes are examined, including a write that MAME ignores. |
| `VRAM_ADDRESS_MISMATCH` | The current LSPC address or modulo differs from the value predicted from the observed CPU register writes. |
| `VRAM_READBACK_MISMATCH` | A VRAM word differs from the last observed write or initial snapshot. The trace records the first differing address and the number of differing words at that sample. |
| `WATCHDOG_GAP` | No valid low-lane watchdog recharge for over the 100 ms software budget. The maximum measured gap and last kick context are retained. |
| `UNEXPECTED_RESET` | Machine reset after the observation is armed. The callback alone does not identify its cause. |
| `VRAM_MIRROR` | Noncanonical LSPC register mirror. **Review indicator**, not proof of an invalid physical access. |
| `SPRITE_LIST_INDEX` | A sampled even/odd active-list entry decodes to a sprite index beyond 380. **Review indicator**. |
| `SPRITE_TILE_RANGE` | An enabled strip references a tile or an auto-animation variant beyond the staged C ROM capacity. **Review indicator** because aliasing can produce a defined result for a particular cartridge. |
| `PALETTE_ACTIVE_ACCESS` | Palette write during the derived active display interval. **Review indicator**, not proof of visible snow or a wrong colour. |
| `CPU_BUS_ERROR`, `CPU_ADDRESS_ERROR`, `CPU_ILLEGAL_INSTRUCTION`, `CPU_DIVIDE_BY_ZERO`, `CPU_CHK`, `CPU_TRAPV`, `CPU_PRIVILEGE_VIOLATION` | Native 68000 exception hook observed vectors 2–8, even when a handler recovers and execution continues. Unexpected synchronous exceptions fail this diagnostic contract. The bus-error vector is monitored but has no injected CPU control in this suite. |
| `CPU_TRACE`, `CPU_LINE_A`, `CPU_LINE_F` | Native vectors 9–11. **Review indicators**, since deliberate tracing and software traps may use them. |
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

Each detailed bus event includes emulated time, frame, PC, SR, DMACT, RASOK, game
phase/stage and derived beam position. Byte values are normalised using the
actual active lane; MAME can supply a duplicated byte and an even callback
address for an odd-byte access.

MAME 0.276 does not expose `screen:vpos()`/`hpos()` through this Lua API.
Coordinates are derived from `time_until_pos` and the screen periods. These
coordinates do not establish cycle-accurate VRAM access latency. Existing
raster probes have their own coordinate conventions and must not silently be
treated as interchangeable with this observer's coordinates.

### VRAM and sprites

In game runs, the observer tracks the LSPC address, data and modulo writes,
including negative steps, lower and upper bank wrap, and upper-bank mirroring.
It compares words written since the previous frame at every frame boundary.
Every 60 frames and at shutdown, it compares all **34,560 words** outside the
sprite-list rows maintained by the video device. For the two active lists at
`0x8600` and `0x8680` it samples the first 96 indices of each. It decodes the
SCB1 tile number and automatic animation attributes using SCB3 height and
chaining. The report counts data writes by VRAM region, including FIX and each
of SCB1 through SCB4.

Four video controls per profile check known FIX and sprite words, inject and
restore separate SCB1 and FIX corruptions, create an out-of-range sprite tile
through the CPU, and alter the emulated LSPC address independently of CPU
writes. The checks read emulator state without writing to the LSPC. Only the
synthetic fixtures inject faults. Writes correctly executed at an unintended
game address and changes overwritten between observations require comparison
with the intended scene or examination of the game code. The observer samples
the active lists at frame boundaries. Electrical timing requires hardware tests.

On 2026-12-06, all 52 synthetic MAME 0.276 traces qualified when reviewed
with the reset-aware validator. In both profiles the probe found the injected
SCB1 change at `0x0040`, FIX change at `0x7123`, address change to `0x7123`,
and the out-of-range tile `0x2000` on strip 1. This run used the diagnostic
cartridge. The WHPR selector and arena replay still requires the game ROM set.

### Contents of the actual ROM windows

`hardware_banks.lua` reads seven words in the bank window and seven in the
fixed window on each armed frame. It never writes a bank selector. A selector
write alone is not evidence that the requested contents were mapped. MAME's
write tap runs before the underlying handler, so comparison happens later in
the frame callback. Invalid byte/alias writes clear the last canonical request.

After reset or remapping, the sampler pauses until a new valid canonical
request. Paused frames are counted, linked to the recorded interruption and
never replaced by invented samples. This avoids comparing a BIOS-selected
empty MVS slot against WHPR's ROM. Unknown windows outside such a pause fail.
The gate checks that every armed frame is either sampled or explicitly paused.

These are **identity samples**, not an exhaustive ROM checksum: corruption
outside the sampled words and a wrong bank selected then left between two
frame samples remain outside this sensor's coverage.

### Exceptions that do not visibly stop the game

`hardware_exceptions.lua` installs native debugger exceptionpoints for vectors
2–11. Ordinary reads of their vector addresses do not count as exceptions.
Vector 47 / `TRAP #15`, used by normal game dispatch, is deliberately excluded.
Both ordinary vector reads and an executed/recovered `TRAP #15` have controls.

The native hook supplies `CURPC`, pipeline `PC`, SR, supervisor SP, IR,
screen-frame/beam and CPU-cycle context. JSON `frame`/`time` identify the later
Lua collection point; they are not labelled as the exact CPU fault time.
Startup and armed counts remain separate. The first 16 details per vector are
retained, while native debugger counters continue counting subsequent events.
Lost console records, missing counter replies, counter regressions, changed
exceptionpoints or cleanup errors make the observation incomplete.

The diagnostic handlers fix their own synthetic exception frames and return
via `RTE`. Recovery is witnessed separately from detection. The control for an
illegal instruction at frame 400 proves that startup faults survive armament
at frame 500. Positive CPU controls exercise vectors 3–11; **vector 2 bus error
is NOT EXERCISED**. An ordinary unmapped Neo Geo read is not a valid way to
manufacture that external bus condition.

## Evidence and verdicts

`report.json` is the complete machine-readable report; `report.md` is its
index. Every run has its own `result.json`, `trace.jsonl` and emulator log.
The report records emulator version/binary SHA-256, source hashes, available
BIOS archive hashes, profile, session and repetition. Game runs additionally
record the input set, software list and concatenated program hashes.

The JSONL protocol is now **schema 2**; older traces do not qualify against
the expanded gate. It has a versioned header, an arm event, sequentially numbered
events and heartbeats, and a final footer. Up to 16 detailed occurrences per
event code are kept, with a separate 64-detail budget for mapping gaps, while
the total occurrence count remains exact. A global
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
actual VRAM data writes, valid watchdog recharges, actual ROM-window samples
and at least one requested/observed bank comparison. Native exception counters
and bounded details must agree and remain healthy through final collection.
A stream of interrupt
acknowledgements alone is not VRAM data coverage. Continue cases also require
DM combat frames, Continue frames and two mode entries.

The Continue cases require a PNG and a state dump at PLAYER SELECT and
MODE SELECT on both visits, and at the Continue screen. A missing capture makes an
otherwise successful run incomplete. The dumps record the FIX map, current
palette words, palette and shadow latches when exposed by MAME, sprite strip
geometry, tile indices, attributes and the two active lists. Use the paired
captures to examine the colours and background reported in issue #7.
[GitHub issue #7](https://github.com/nic034/worldheroesperfectR/issues/7)
The report records that the visual appearance still needs manual assessment.

In the MVS reset and watchdog-starvation **synthetic controls**, the expected
outcome includes the BIOS changing its memory mapping after the reset. The
observation correctly stays `INCOMPLETE`. Only the control can pass, and only
if the expected reset/fault is seen, every mapping-gap detail follows that
reset, every reason/mode is a matching read or write mapping change, all such details are retained,
and there is no other integrity or coverage error. During the declared AES and
MVS reset controls, the BIOS can reinitialize the palette during active display.
The raw indicator is retained. The control tolerates it only when the full
observer count and the retained details place all such writes in BIOS code
after the reset.

The observer installs its bus taps at frame 400 and arms the bus/window
contracts at frame 500 by default. It **does not qualify earlier boot MMIO or
bank traffic**. Native exceptions are observed from registration, including
startup, with the actual starting frame/time recorded; execution before that
registration is not claimed. Use the existing
[startup/title bench](STARTUP_LOGO_VALIDATION.md) for that separate scope.
Source files are hashed at suite entry and checked again after every run;
editing the bench while it runs invalidates its observation.

### Continue and palette evidence

The new scenario requires this ordered route:

1. First character cursor and mode entry, followed by the selector's return
   to bank 0 and an active DM combat.
2. At least 120 **consecutive** active combat frames, then the documented accelerated-defeat setup
   already used by `crom_deathmatch.lua`.
3. An actual Continue state with DM active. Start is sent only after this is
   observed.
4. A new character cursor, a new mode entry, its return to bank 0, and 120
   consecutive active frames of the second combat.

Leftover combat variables do not substitute for the second selector exit.
The versus variant must actually reach the same route; a different game flow
does not count as a successful Continue test. The defeat is explicitly marked
as accelerated, not natural play.

At each mode entry, the driver checks the Deathmatch choice bits in `0x10C555`
for every active player before sending A. It records the selector visit and
each check, retries Right only for players whose bit is missing, and fails
after five checks if the required choice is still absent. A character-select A
queued for J2 is suppressed if MODE SELECT opens before that input fires.
The versus Continue prompt uses state 1 with the surviving J2 active, so the
driver also requires the visible FIX `CONTINUE` lettering before resuming the
defeated J1. The host tests cover delayed and missing choices and a missing
prompt. On the published kit, the full solo and versus routes passed in MAME
0.276 on AES and MVS. Their hardware-contract verdict remains FAIL because
stock WHP writes bytes to the bank-port alias `0x2FFFFE`; physical hardware
qualification remains open.

## Tests and remaining physical work

```sh
python tools/build/audit_release.py --report work/release-audit.json
python tools/mame/test_raster_probe.py
python tools/mame/test_hardware_watch.py
python tools/mame/test_hardware_banks.py
python tools/mame/test_hardware_exceptions.py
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
- [MAME exceptionpoint documentation](https://docs.mamedev.org/debugger/exceptionpoint.html),
  checked against [the 0.276 debugger dispatcher](https://github.com/mamedev/mame/blob/mame0276/src/emu/debug/debugcpu.cpp)
  and [the 0.276 68000 generator](https://github.com/mamedev/mame/blob/mame0276/src/devices/cpu/m68000/m68000gen.py).
- [MAME 0.276 passthrough handlers](https://github.com/mamedev/mame/blob/mame0276/src/emu/emumem_het.cpp):
  write taps precede the underlying write handler.

# Hardware bench sensor validation — 6 December 2026

**16/16 synthetic controls passed in MAME 0.276. 92 local ROM-free tests passed.**
This establishes that the tested faults reach the observer and validator on
the measured AES/MVS profiles. It does not qualify WHPR gameplay or physical
hardware. The published IPS payload was not modified.

[Complete report and source hashes](evidence/hardware-2026-12-06/report.json)
include the raw `trace.jsonl`, normal emulator log and, on MVS, `mame-error.log`
in each run directory. Machine-local path prefixes are normalised in the
published report; raw trace bytes, session IDs, observations and file hashes
are preserved. Generated fixture ROMs and BIOS archives are not included.

## Actual emulator results

Each run completed with process exit code **0**, observed **400 distinct
frames**, and retained its own session and evidence. Both healthy baselines
observed one bank write, 381 VRAM data writes and 991 watchdog recharges.

| Original diagnostic stimulus | AES / UniBIOS 4.0 | MVS / Europe | Required observation |
|---|---|---|---|
| Healthy baseline | PASS | PASS | No event |
| Bank write outside canonical register | PASS | PASS | `BANK_PORT_ALIAS` |
| Byte bank write | PASS | PASS | `BANK_BYTE` |
| Bank 7 in compact 8 MiB image | PASS | PASS | `BANK_RANGE` |
| Bank 1 with DM raster/IRQ state active | PASS | PASS | `BANK_IRQ_ACTIVE` |
| Byte write to LSPC | PASS | PASS | `VRAM_BYTE` |
| Stop watchdog recharges | PASS | PASS | `WATCHDOG_GAP`; MVS also reports a reset and mapping interruption |
| Undeclared soft reset | PASS | PASS | `UNEXPECTED_RESET`; MVS also reports mapping interruption |

These are **control verdicts**. Healthy traces are `PASS`; the injected faults
produce failing observations. The two MVS reset paths produce `INCOMPLETE`
observations because BIOS remapping creates 15 `TAP_GAP` events. Their control
expectation explicitly requires fully witnessed post-reset mapping gaps and
permits no other integrity or coverage error. The game validator still rejects
the same incomplete observation. All 15 details were retained in each case.

The MVS starvation run also contains `watchdog_fired: reset issued` in its
emulator log. The reset notifier itself retains `cause=not_determined`; no
automatic causal attribution is applied to individual callbacks. AES detects
the gap even though its 0.276 machine configuration has no watchdog device.

## Local regression tests

| Suite | Tests | Result |
|---|---:|---|
| Export/patcher regression | 5 | PASS |
| Existing scenario-result parser | 12 | PASS |
| Actual raster Lua probe in a memory host | 9 | PASS |
| Hardware evidence, original fixture and orchestration | 35 | PASS |
| Actual hardware-observer Lua in a memory host | 22 | PASS |
| Actual Continue Lua in a memory host | 9 | PASS |
| **Total** | **92** | **PASS** |

The evidence tests reject, among other cases, stale sessions, missing footers,
duplicate JSON keys, frozen clocks, missing heartbeats, contradictory counts,
Lua/process failures and silently unsuccessful negative controls. The Lua
tests inject byte-lane errors, remapping, lost callbacks, trace overflow and
I/O failures including errors after a footer was written.

The release audit also passed for all 24 output component descriptions and
the unchanged kit SHA-256:

```text
10ba1a1cd2cbd9a8828e9b02096e96266f880727172baeed3f866658e2f944cc
```

## Problems found in the initial bench implementation

The first trials were rejected, not reused as passing evidence:

- The Lua screen API in MAME 0.276 lacks direct `vpos`/`hpos` methods. The
  observer now derives coordinates from the exposed timing APIs. Separate
  diagnostic checks agreed with the LSPC vertical counter and programmed
  screen positions.
- The memory-change notifier retained a callback tied to an autoboot
  coroutine that could be collected. Holding that coroutine alive removed
  intermittent crashes in the repeated baseline and final matrix. Tap
  reinstallation is also deferred rather than modifying handlers from their
  own change notification.
- The MVS BIOS scanned away from the original diagnostic cartridge to an
  empty slot. The fixture now identifies its own ROM early and selects its
  slot before arming. This is diagnostic setup, not proof of normal boot.
- Enabling MAME's debug log on AES produced excessive unmapped-watchdog
  traffic. AES keeps the bounded observer trace and normal emulator log;
  MVS additionally keeps the watchdog debug log.

## Qualification still open

- **WHPR runtime with this observer: NOT RUN.** The original WHP input or a
  reconstructed `whpdm.zip` was unavailable in the accessible workspace.
- **Continue corruption and dark text: not declared fixed.** The ordered
  scenario and its failure gates are implemented and tested; the actual game
  route and the captured colours remain to be checked.
- **Physical AES/MVS and cartridge implementations: NOT RUN.** No electrical
  timing, physical reset, flash-cart compatibility or video result is inferred
  from the synthetic controls.
- Observation begins at frame 500; earlier startup has its own existing title
  and boot bench. Exact VRAM latency and per-line sprite limits are outside
  this observer's proof.

See [commands, evidence contract and physical checklist](HARDWARE_BENCH.md).

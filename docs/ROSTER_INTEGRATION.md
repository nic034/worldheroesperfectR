# Twentieth fighter: engine integration preflight

**Status (2026-12-17): preparation only.** ID 20 is reserved for the requested
roster expansion, not playable. The production kit and all exported ROM
fingerprints are unchanged. This work adds read-only diagnostics and a
structural contract, not a new game character or copied WH2 assets.

## Verified against the current release

Rebuild the usual IPS kit from a supported original WHP archive, then run:

```sh
python3 tools/build/roster_integration_audit.py OUT --report roster-preflight.json
```

The command pins the exact current P1/P2 pair, verifies the reader instruction
contexts, checks all 7,296 native states and inspects the existing Death Match
trap allocation. It does not write a ROM, and will not overwrite a report.
[Recorded preflight](evidence/roster-id20-preflight-2026-12-17.json)
was produced from version A using the official patcher.

| Reader family | P1 CPU addresses | D0 on entry | ID 20 threshold |
|---|---|---|---|
| Class | `0x153BA`, `0x1548E` | state index | `0x1C80` |
| Script, pre-scaled | `0x153DA`, `0x154AE` | four-byte offset | `0x7200` |
| Script, unscaled | `0x160A6`, `0x1614E`, `0x16202`, `0x16310` | state index | `0x1C80` |

The classes occupy 384 bytes per fighter and the script pointers 1,536 bytes,
for a separate ID 20 row totaling 1,920 bytes. ID 20 spans state indices
`0x1C80..0x1DFF`. The current class table ends at `0x5B904`, where the
damage-resistance data starts. The native script table ends at `0x6472C`.
No new free-space allocation is inferred from padding alone.

Native script pointers: 7,141 in fixed P1, 155 in the switchable combat
window. The existing selector reservation preserves 80 native direction
entries and 20 native coordinates, and leaves ID 20 unreachable by cursor.

**Attack-group conflict:** the natural group 19 for ID 20 begins at
`0x980`. The existing trap attacks `0x990..0x993` use this group. The
preflight checks the reaction, ground-state, air-state and damage records in
the normal combat window and all five Death Match combat windows (selectors
0, 2–6). Do not assign group 19 to the new fighter, extend those tables in
place, or repurpose the existing traps.

## Phase 2: allocation, reader routing and resource budget

Run the following read-only diagnostics on the same rebuilt OUT directory:

```sh
python3 tools/build/roster_allocation_audit.py OUT --report allocation.json
python3 tools/build/attack_contract.py OUT --report attack-layout.json
python3 tools/build/fighter_sprite_contract.py OUT --report sprite-space.json
```

The reproducible source fingerprints and results are recorded in
[state allocation](evidence/roster-id20-allocation-2026-12-17.json),
[attack layout](evidence/roster-id20-attack-layout-2026-12-17.json) and
[standard/C32 sprite capacity](evidence/roster-id20-sprite-space-2026-12-17.json).

### State row and timing

| Screening result | Fixed P1 | Common combat-window address |
|---|---:|---:|
| Longest word-aligned homogeneous 00 or FF run | 1,020 B | 690 B |
| Class-sized candidates after exclusions | 6 | 23 |
| Contiguous pointer-row candidates (1,536 B) | 0 | 0 |
| Full table relocation candidates | 0 | 0 |

Two native script entry pointers even land inside apparent fixed-P1 padding.
The survey excludes these complete runs and documented reservations. It does
not prove any remaining interval is unused. A same-address bank reservation
must hold in every one of the six combat windows.

`state_reader_model.py` implements synthetic address/CCR qualification and
a fragmented row format: one 384-byte class interval and three separate
512-byte pointer pages of 128 entries each. The model routes a native index
to its original table and an extension index to a biased page base, leaving
D0 and the original continuation intact. The class readers use ADDA.W; the
script readers use ADDA.L, two with pre-scaled offsets and four with further
scaling in their continuation. Dirty upper D0 bits cannot be assumed harmless
in script readers.

Synthetic tests exercise all 7,680 indices at all eight readers under three
layouts (184,320 index/reader/layout combinations), register and CCR boundaries,
and encoding/reconstruction of fragmented pages. This tests the model, not an
assembled helper. A conditional shared reader would add native instructions;
full-table relocation could retain the instruction form but has no contiguous
padding candidate in the current layout. Neither strategy has proven timing
neutrality. Do not install either in the published P1 before ownership,
assembly and MAME timing qualification.

### Attack and collision allocation

All ten attack directories have 32 pointer slots. Across every combat bank,
groups 20–31 currently alias the system group 19. They are **not** known free
or unreachable. The total row size per independent group is 2,240 bytes
(eight 256-byte rows, one 128-byte row and one 64-byte row; the latter's packed
semantics are unqualified).

The flat collision directory at `0x22ED8A` contains 2,560 pointers terminating
at `0x23158A`, which is also the first collision record. Extending directly
into group 20 would overwrite live collision data.

`attack_contract.py` verifies the geometry and all 2,560 native/system
collision pointers in each bank. For example, a hypothetical group-20
full-directory relocation would reserve 10,752 bytes for 2,688 collision
pointers plus 2,240 bytes of attack rows per bank: 12,992 bytes, excluding
new collision records and scripts. Its structurally validated plan requires
66 separate reservations with actual source-window/preimage hashes, and
independent ownership/dispatch evidence references. The large relocation
has no contiguous padding candidate. A compact separately dispatched
collision extension may be considered only after qualifying its native timing.
No group, location or pointer update is authorized by the validator.

### Original resource preparation and NeoSD C32

The two current NEO exports share 84,537 physically all-zero tiles below
`0x40000`. Excluding the entire three existing C32 destination ranges and
the explicit eight-tile blank reservation leaves **699 candidate tiles**,
including a largest contiguous run of 440 tiles (`0x18248..0x183FF`).
These represent capacities for screening, not allocations: native frames
may read zero-filled tiles deliberately.

`tools/art/fighter_tiles.py` prepares an atlas from caller-supplied original
or authorized 4bpp indexed frames (palette index 0 transparent). It verifies
tile-aligned dimensions and planar round-trip, skips transparent cells and
deduplicates byte-identical tiles across frames. Logical atlas ordinals are
not physical sprite addresses. `fighter_sprite_contract.py` validates
proposed physical lower-C32 reservations and source hashes in both exports,
payload hashes and normalized frame references. It never writes sprite ROM,
and external ownership evidence is not independently verified. No game art
or audio was imported or created in this phase.

## Phase 3: machine-word probe and collision reader qualification

The fragmented state model now has an executable **synthetic** helper probe.
Generate and independently assemble the original helper source:

```sh
python3 tools/build/state_reader_probe.py --llvm-check --report helper-probe.json
python3 tools/build/collision_dispatch.py OUT --report collision-dispatch.json
python3 tools/build/fixed_tail_audit.py OUT --report fixed-tail.json
```

Omit `--llvm-check` on hosts without libLLVM 19 with its M68k backend. The
optional assembler wrapper isolates LLVM in a subprocess, accepts only
relocation-free ELF32 big-endian .text, and validates entry symbols. LLVM 19
does not reliably parse some status-register instructions; sensitive words
are encoded explicitly. The emitted 186-byte probe matches independent LLVM
assembly byte for byte. [Machine-word evidence](evidence/roster-id20-helper-probe-2026-12-17.json).

The probe simulates JSR, saves SR, selects the native or a biased extension
base, and returns with RTR to restore CCR and PC. A restricted instruction
decoder tests 61,440 valid state-index/site combinations and all CCR patterns
at page boundaries; it is not a full 68000 emulator or a MAME run. The valid
path restores all registers other than the original destination An, the
stack pointer, CCR and return PC; transient stack depth is six bytes.

| Shared-reader family | Native base-load clocks | Probe including call/return | Added clocks |
|---|---:|---:|---:|
| Class | 12 | 82 | +70 |
| Script | 20 | 96 | +76 |

These estimates use nominal MC68000 [instruction timings](https://wiki.neogeodev.org/index.php/68k_instructions_timings),
not measurements on AES/MVS. They exclude bus waits, prefetch and interrupt
timing. The shared-reader helper is **rejected for production** pending a
different native-timing-preserving strategy. The malformed-extension trap is
a probe diagnostic, not proposed production error handling.

The direct collision-reader inventory identifies 20 fixed P1 base loads and
one direct literal reader at `0x201E96` in each of the six combat windows.
Changing the bank header alone would miss this literal. Seven readers mask
their index with `0x07FF`: a group-20 attack cannot be represented through
that mask. Their real reachability and packed index semantics are unknown;
blindly removing the mask is unsafe. The inventory is not proof of all
indirect readers. [Collision reader evidence](evidence/roster-id20-collision-dispatch-2026-12-17.json).

A separate 128-pointer group-20 page is 512 bytes, rather than a relocated
10,752-byte whole directory. Together with the ten independent attack rows,
this reduces the hypothetical reservation budget from 12,992 to 2,752 bytes
per combat window, before collision records, scripts and code. The split
route is synthetically verified for native and unmasked extension indices;
masked extension intent is rejected. Twenty-one common padding runs can
fit 512 bytes, but **no location is certified unused**. This option still
needs an actual allocation, reader/producer semantics, and measured timing.

### Five actual indexed-table rows, not free padding

The fixed P1 audit decoded five live auxiliary tables whose tails were
previously tempting homogeneous zero runs. Each uses
`(fighter_id - 1) & 31`, so ID 20 already has a natural row:

| Table | ID 20 row (end exclusive) | Bytes |
|---|---|---:|
| `0x35B16` | `0x35C46..0x35C56` | 16 |
| `0x39666` | `0x39B26..0x39B66` | 64 |
| `0x3A316` | `0x3A576..0x3A596` | 32 |
| `0x3AD1C` | `0x3AF7C..0x3AF9C` | 32 |
| `0x3B180` | `0x3B640..0x3B680` | 64 |

All five ID-20 rows are zero in the current release (208 bytes combined).
The surrounding rows belong to native tables, not new script storage. One
matrix has 31 observed rows despite the 32-row mask. The sixth plausible
padding run remains unqualified. Six selector-bank JSR instruction-shaped
matches target one of the tails; their reachability is unproved. See the
[pinned fixed-tail audit](evidence/roster-id20-fixed-tail-2026-12-17.json).

A separate one-based 20-entry dispatch directory at `0x49FF4` ends at
`0x4A044`. ID 20 would read existing subroutine instructions as a pointer.
The native state-table extensions in place are also unsafe: the extra class
row would overlap the damage-resistance table, and the extra pointer row
would overlap a 304-entry directory and 320 bytes of its pointed-to records.
A group clamp at `0x4C9AC` maps group >=19 to group 18 in one attack-effect
lookup. This is separate from the seven masked collision readers.

These findings identify exactly which auxiliary rows may receive purpose-built
data after semantic qualification, not an authorization to populate them
with placeholders or to repurpose the tails. Keep the 19-fighter production
ROM unchanged until all dispatch paths and ownership are qualified.

## Implementation boundary

`tools/build/fighter_contract.py` defines the separate row, native/extension
routing, and explicit script reservations. It requires aligned, nonzero
pointers, an owned script payload at each entry and coverage in every relevant
combat window, with consistent source and payload fingerprints. Evidence
digests are references, not verification of the contents of external reports.
The contract does not parse script semantics and cannot enable the slot, even
if all evidence references are supplied.

The source-only unit tests cover valid and invalid table layouts, all state
indices, bank coverage, overlapping reservations, missing payloads and the
disabled selector. The tests also run during `tools/build/audit_release.py`.
Python optimization must not disable validation.

## Gates before activation

1. Independently prove separate row, helper and nonconflicting attack/collision
   allocations. Design the reader hooks for each of the three ABI families;
   preserve registers, continuation semantics and native timing.
2. Supply complete original or authorized fighter resources, including indexed
   portraits, animation scripts, collision and command data, palette, sound,
   CPU behavior and ending resources. Audit the standard and C32 sprite mappings.
3. Qualify state transitions, knockdowns, fire/electricity and other traps across
   all combat banks, both controllers, CPU, joins, Continue, attract, endings
   and save handling.
4. Replay the full AES/MVS MAME regression matrix and compare native combat and
   raster timing, including Jungle and the three stage-local fixes. Hardware
   checks on NeoSD and MiSTer remain necessary.
5. Only then enable the selector and rebuild the usual IPS kit using both WHP
   input variants.

Phase 3 release audit: static checks PASS, 291 unit tests PASS (37 new tests also pass with `python -O`); LLVM-19 tests were executed locally, and skip on hosts lacking the optional backend. Version A rebuild PASS with the published NEO fingerprints and ROM contents matching. ZIP container hashes may vary with archive metadata.

No new MAME run is claimed for this source-only preflight. Existing gameplay
remains the published 19-fighter build.

## Phase 4: compact synthetic helper and faster allocation screening (2026-12-19)

The original shared-reader experiment is now **166 bytes instead of 186
(20 bytes / 10.75% saved)**. The unscaled and pre-scaled script ABIs share
identical page-0, page-1 and failure tails. Page 2 deliberately retains two
local fall-through tails so no valid path gains a branch or an instruction.
`build_probe(compact=False)` reproduces the previous machine-word SHA-256.
The independently assembled LLVM-19 text and entry symbols match both forms.

The [new machine-word report](evidence/roster-id20-helper-compact-2026-12-19.json)
compares all 61,440 valid reader/index executions against the previous
encoding and the abstract ABI model: identical registers, CCR/SR,
continuation PC, nominal cycles, instruction count and stack depth. Additional
unit cases compare all CCR patterns at page boundaries, relocation in a
second synthetic layout and malformed extension offsets, ignoring only the
expected changed trap PC. This is still a restricted CPU decoder, not MAME.
Native overhead versus the *production base-load instruction* remains +70
clocks for class and +76 clocks for script. The compact helper is therefore
still rejected for production; it does not make ID 20 playable.

The host allocation scanner now clips subsequent bank scans to surviving
sparse intervals, retaining the original full pass for dense or highly
fragmented input. It never merges fill transitions across previous interval
boundaries. It matches the original algorithm on 600 deterministic random
cases (including odd base addresses), explicit dense/sparse/fragmented
cases, and six-window synthetic benchmark fixtures. Run:

```sh
python3 tools/build/state_reader_probe.py --llvm-check --report helper-compact.json
python3 tools/build/benchmark_roster_allocation.py --report bank-scan-benchmark.json
```

[Host scan measurements](evidence/roster-id20-scan-benchmark-2026-12-19.json)
(9 alternating repetitions, 6 x 1 MiB per case) show 122.791 ms to 20.537 ms
for the sparse fixture (5.979x); dense and fragmented fixtures measured
1.832 to 1.966 ms and 186.383 to 194.809 ms respectively. All returned the
same candidate intervals. These are host-only wall-clock results and vary
by machine and load; no game framerate or hardware latency gain is claimed.

Source qualification: [all 25 unit-test scripts](evidence/roster-id20-source-tests-2026-12-19.json) listed in `audit_release.py`
passed (295 tests total, no skips); the 30 tests in the two modified suites
also passed under `python -O`. No new full IPS audit/rebuild, MAME gameplay
run or physical hardware run is claimed for this source-only revision.
The shipped ROM and IPS assets remain untouched. The production selector
continues to expose 19 fighters; no commercial character assets were added.

## Phase 5: MAME CPU qualification and extension-only route (2026-12-19)

The original shared-reader experiment is now qualified on **MAME 0.276's
emulated Neo Geo MC68000**, not just the restricted Python decoder. The new
`tools/mame/roster_emulator_bench.py` builds a disposable original diagnostic
cartridge containing synthetic tables, a self-checking CPU program, blank
sprite/audio data and the three original probe encodings. It uses an external
user-supplied BIOS; no BIOS, commercial character or game data is shipped.
Lua verifies the fixture signature and redirects the emulated CPU once after
BIOS startup. All comparisons are performed by the MC68000 program itself.
This deliberately does not exercise a normal game boot or gameplay.

### Preclassified extension-only entry

`build_probe(extension_only=True)` emits a 142-byte helper instead of 166
bytes. It is an alternative **synthetic** architecture for a caller that has
already selected the extension route; the helper will trap on a native or
invalid index. It keeps both original script ABI scales, the separate class
row and three pointer pages, the pre-existing stack/CCR contract and the
same fall-through strategy. It removes the unused native base-load tails.
A separate synthetic direct-native route uses only the original LEA/MOVEA.L
base-load instruction, not a call to a shared helper.

| Reader ABI | Direct native | Shared helper, native | Shared helper, extension | Extension-only, extension |
|---|---:|---:|---:|---:|
| Class word index | 12 | 82 | 100 | 98 |
| Pre-scaled script | 20 | 96 | 150 | 148 |
| Script, LSL.W | 20 | 96 | 114 | 112 |
| Script, two ADD.L | 20 | 96 | 114 | 112 |

These are **MAME debugger `totalcycles` differences at the exact base-load
entry and return boundary** for the first native index and first extension
index, not model estimates or physical measurements. AES/UniBIOS 4.0 and
MVS/Euro returned identical deltas; compact and reference variants matched.
The shared helper still adds 70/76 clocks on native calls. The extension-only
entry is two clocks faster on the sampled extension calls; it can leave the
native reader untouched only if a real, existing upstream dispatch can select
that route without extra native work. No such game producer has been qualified,
and these timings do not prove raster latency or frame-rate improvement.

### Emulator results

Each profile executed **94,976 valid cases** in 16 groups: all 7,680 indices
and all 32 CCR values at the eight boundary indices for each of the four
base-load/continuation families in both shared variants; 7,296 native indices
per direct-native family; all 384 extension indices and all CCR patterns at
six extension boundaries per extension-only family. The harness checks all
D/A registers (apart from the intended base target), SR, stack pointer,
effective address, post-continuation SR and actual synthetic table payload.
It also rejects an intentionally incorrect expected A1 without recording a
single passed case. A separate 16-case guard test per profile routes malformed
or native inputs into the extension-only entry and requires actual exception
vector 4, the expected saved PC/SR, correct six-byte exception frame above
the pending JSR return address, and restoration of the stack and flags.

| Configuration | Valid cases | Invalid/native misroute exception cases | Wrong expected address control |
|---|---:|---:|---|
| AES / UniBIOS 4.0 | 94,976 / 94,976 | 16 / 16 | Correctly rejected |
| MVS / Euro | 94,976 / 94,976 | 16 / 16 | Correctly rejected |

[Machine-readable MAME report](evidence/roster-id20-mame-2026-12-19.json),
[raw emulator output](evidence/roster-id20-mame-2026-12-19.log) and
[source test results](evidence/roster-id20-mame-source-tests-2026-12-19.json).
All 26 source-test scripts listed in `audit_release.py` passed (302 tests);
the 16 tests in the modified/new reader and MAME-harness suites also passed
with `python -O`. The extension-only variant was cross-assembled using LLVM 19.
The original CPU runner was assembled with GNU binutils 2.44 (`-m68000`).

Reproduce with a locally installed MAME, m68k GNU binutils and user-provided
`aes.zip`/`neogeo.zip` BIOS archives:

```sh
python3 tools/mame/roster_emulator_bench.py --mame /usr/games/mame \
  --binutils-prefix m68k-linux-gnu- --bios-dir /path/to/roms \
  --out /path/to/new-roster-bench --timing
```

Still blocked: prove actual producer-side routing and ownership, resolve all
attack/collision (including masked) and auxiliary dispatch paths, provide
complete original fighter resources, and replay the actual game regression
matrix before activation. No full IPS rebuild or real game MAME test was
performed here. Production selector, IPS and exported ROMs remain unchanged;
ID 20 remains disabled.

## Phase 6: joint capacity screen and 8 MiB bank-boundary diagnostic (2026-12-19)

The production P1/P2 format remains **2 MiB + 6 MiB**. The separately supplied
older software-list XML declares 9 MiB program and 44 MiB sprites; its P1
continuation reverses the two 1 MiB halves. It is not interchangeable with
the current catalog. The current standard C mapping is 64 MiB, but new
resources intended for both standard and C32 exports must respect the 32 MiB
C32 tile-address ceiling (262,144 tiles, 128 bytes each). Neither a large
mapped region nor an apparently blank tile establishes ownership.

The supplied BIOS ZIP passed CRC checks; all 38 member payloads were identical
to the earlier bench input. MAME 0.276 `-verifyroms aes` and
`-verifyroms neogeo` both passed. The original state-reader fixture was rerun:
94,976 valid reads and 16 exception guards per profile; the wrong-oracle
negative control was rejected in both profiles. No BIOS or supplied XML is
redistributed.

### Minimum joint budget (not a complete fighter budget)

| Area | Known minimum | Current result |
|---|---:|---|
| Fixed 68000 ROM | 2,062 bytes | 384-byte class row, three 512-byte pointer pages, 142-byte synthetic extension-only helper; no packing in the reported remaining subset |
| Six combat windows | 2,752 bytes each; 16,512 total | A 512-byte collision pointer page and ten attack rows fit geometrically in the 21 reported common runs; ownership unproved |
| Shared C32 sprite tiles | Payload size not established | 699 candidate zero tiles (89,472 bytes), largest run 56,320 bytes; no proven owned tile |
| Other resources | Not established | Script bodies, collision records, portraits, palettes, AI, audio, auxiliary dispatch/rows, actual runtime hooks and broader integration remain unbudgeted |

Five of the six formerly class-sized fixed candidates intersect live indexed
tables; the sixth is unresolved and excluded. In the remaining reported
subset the largest run is 246 bytes, insufficient even for a contiguous
384-byte class row under the current design. The reports are historical
screening subsets, not an exhaustive fresh ROM audit. Therefore this is a
blocker for the current placement proposal, **not proof that no alternative
design can ever fit**. Candidate-only packing of attack rows assumes that
their eventual directory retargeting is independently validated. The
2,062/16,512-byte numbers exclude all unmeasured payloads and are lower bounds,
not a space reservation or a size estimate for a complete character.

`tools/build/roster_capacity_gate.py` checks supported XML loads in both byte
lanes, including legacy continuation, and rejects region overflow and
overlapping mapped bytes. The placement checker rejects missing independent
grants, partial tiles, overlaps, known protected intervals, the selector
bank, out-of-range addresses, and inconsistent combat replicas. Grants must
come from a separate ownership audit tied to the same inputs; a successful
geometry check is **not** evidence that the nominated ranges are unused or that
the plan covers every resource. The command produces a read-only screening
report and never writes a program or enables ID 20.

### Actual emulator bank-boundary test

The additional original 8 MiB diagnostic uses synthetic fixed and banked
payloads at deliberately selected test addresses, not allocations proposed
for the game. The 68000 reads each word of the minimum-size rows plus leading
and trailing guard words. It switches all seven bank selectors in ascending
and descending order (including a distinct sentinel in non-combat bank 1).
The final fixed guard is at the 1 MiB window limit; the final combat guard is
just before the conservative protected bank tail. Each payload has a
bank-specific pattern. All read counts are checked by the host. No game code,
sprites, or original game content is included.

| Configuration | Positive word reads | Leading-guard corruption | Trailing-guard corruption | Wrong bank |
|---|---:|---|---|---|
| AES / UniBIOS 4.0 | 17,823/17,823 | Detected at first read | Detected after 2,438 reads | Detected after 1,041 reads |
| MVS / Euro | 17,823/17,823 | Detected at first read | Detected after 2,438 reads | Detected after 1,041 reads |

The test intentionally corrupts a guard in the synthetic ROM or selects an
incorrect bank; it does not simulate writes to real ROM hardware. It does
not render sprites, run gameplay or qualify a physical cart. All 28 source
test scripts (321 tests) passed; the 19 new tests also passed with Python
optimization enabled. The [machine-readable capacity and emulator
report](evidence/roster-id20-capacity-2026-12-19.json) records the source
fingerprints, catalog geometry, BIOS checks, emulator counts and source tests.

Reproduction:

```sh
python3 tools/build/roster_capacity_gate.py
python3 tools/build/test_roster_capacity_gate.py
python3 tools/mame/roster_capacity_bench.py --mame /usr/games/mame \
  --binutils-prefix m68k-linux-gnu- --bios-dir /path/to/roms \
  --out /path/to/new-capacity-bench
```

**Release gate remains closed:** prove ownership of every actual reservation
and quantify all original/authorized payloads before any activation or full
gameplay regression. The production selector, patcher, IPS and exports are
untouched.

## Phase 7: lossless state and sprite compaction (2026-12-19)

### Compact original value-reader alternative

The original 1,920-byte class/pointer state row can be represented exactly as
a dictionary of distinct (class, 24-bit canonical script address) pairs.
The new tool `roster_state_compaction.py` accepts a validated state row,
rejects more than 256 different pairs without truncation, uses 4-bit IDs for
up to 16 pairs and byte IDs otherwise, and preserves every pointer and class
on decoding. A descriptor contains the address in the upper 24 bits and the
class in the low byte. Byte index rows are split into two 192-byte fragments;
dictionary pages are independently located and word-aligned. The decoder
validates local row index and dictionary ID, preserves SR, D0 and other
unmodified registers, and returns D1=-1/A0=0 on an invalid index or ID.

This is an alternate **value-read** ABI, not a transparent replacement for
the existing base-load helpers: a future producer/reader route must explicitly
choose it for the extension. The native route has not been changed. No
production reader, script, state or selector is installed.

We swept every dictionary cardinality 1–256 and equal dictionary page length
16–60. Code sizes were cross-assembled using GNU binutils for each page count;
the selected decoder for each exercised configuration was assembled again and
its size checked. Exact indivisible-block packing against the six historical
candidate lengths (246, 246, 216, 216, 214, 210 bytes) gives:

| Distinct state pairs | Compressed data | Helper | Total | Candidate-only geometry |
|---:|---:|---:|---:|---|
| 16 | 256 B | 80 B | 336 B | Fits |
| 64 | 640 B | 104 B | 744 B | Fits |
| 96 | 768 B | 104 B | 872 B | Fits |
| 128 | 896 B | 124 B | 1,020 B | Fits |
| 160 | 1,024 B | 124 B | 1,148 B | Fits |
| 187 | 1,132 B | 144 B | 1,276 B | Fits |
| 188 | 1,136 B | 144 B | 1,280 B | Does not fit |
| 256 | 1,408 B | 164 B | 1,572 B | Does not fit |

187 is the largest fitting dictionary in this restricted sweep, not an
absolute capacity bound. Compared with the historical 2,062-byte minimum
(the uncompressed row and prior different-ABI helper), the 128-pair example
saves 1,042 bytes (~50.5%). The complete character's distinct pair count and
payloads are unknown; neither this nor any candidate-only packing is a
reservation or a demonstration that the complete fighter fits. All ownership
and additional script/collision/graphics/audio payloads remain unqualified.

The original synthetic MAME 0.276 diagnostic ran 10,560 CPU cases per profile
(11 variants, 960 each: 832 valid state/CCR cases and 128 invalid-index
cases). It checks exact values, untouched registers, stack and SR. An
out-of-dictionary ID is injected in a separate run and must return the exact
invalid sentinel after the preceding 3,840 successful cases. Both profiles
passed both runs. The debugger measures the complete alternate value-read
call, including JSR and return. The class-low-byte representation reduced
the helper by 10 bytes and the sampled compact calls for the common variants
by 28 clocks relative to the prior class-high-byte representation.

| Variant | Sampled CPU cycles (AES and MVS identical) |
|---|---:|
| Uncompressed synthetic value reader | 184 |
| Packed 16 distinct pairs | 276–288 |
| Packed 64/96 distinct pairs | 292 |
| Packed 128/160 distinct pairs | 292–318 |
| Packed 187 distinct pairs | 292–344 |

These are measured selected-state samples, not worst-case CPU guarantees,
physical console timing, actual gameplay latency or a comparison with the
prior base-load ABI. The packed route costs more CPU than the uncompressed
value-reader route; isolate it to the extension and qualify the actual game
producer before considering activation. An earlier intermediate MVS
negative-control run terminated before the diagnostic was armed with MAME
exit 3 (missing input port IN5). The complete repeat of that variant and the
complete final optimized run passed on AES and MVS; the incident is recorded
rather than treated as a successful diagnostic.

### Exact sprite flip deduplication

The existing exact atlas compiler stays unchanged. The new optional
`compile_frames_with_flips` deduplicates tiles that are identical after
horizontal and/or vertical flips, and returns explicit SCB1 orientation bits.
It preserves each original indexed pixel, palette index, transparent cell
and column-major tile order; remapped tile indices must still satisfy
external ownership and C32 checks. Hardware auto-animation is deliberately
excluded from this remapping.

On an original synthetic set of 128 asymmetric tiles and their three mirror
variants, the exact compiler stored 512 tiles and the new compiler 128
(49,152 bytes saved, 75%). This is a mirror-rich diagnostic set, not an
estimate of savings for actual character assets. A separate generated
original cartridge displayed four exact tiles, then displayed one canonical
tile four times with the proper SCB1 attributes. Both MAME AES and MVS
produced **zero pixel differences across a stable 320×224 screen**; clearing
the flip bits in a negative control changed 614 pixels in each profile.
The four displayed synthetic tiles had 1,024 visible pixels and 16 distinct
screen colors. No existing game sprite data was used.

All 32 source test scripts (338 tests) passed; all 17 new tests passed under
Python optimization as well. See the [compaction and emulator report](evidence/roster-id20-compaction-2026-12-19.json) for the candidate-size
sweep, exact measurements, profile outcomes and limitations.

Reproduce using the external BIOS directory:

```sh
python3 tools/build/test_roster_state_compaction.py
python3 tools/art/test_fighter_tile_flips.py
python3 tools/mame/roster_state_compaction_bench.py --mame /usr/games/mame \
  --binutils-prefix m68k-linux-gnu- --bios-dir /path/to/roms \
  --out /path/to/new-compaction-bench
python3 tools/mame/roster_flip_bench.py --mame /usr/games/mame \
  --bios-dir /path/to/roms --out /path/to/new-flip-bench
```

Production game code, IPS kit and released exports remain unchanged. The
extension remains disabled pending independently owned resource reservations,
complete original/authorized payloads, actual game dispatch and gameplay
qualification.

## Phase 8: joint extension package and separate state/collision entry gates (2026-12-19)

The previously isolated compaction, script, attack/collision and flip-atlas
contracts now meet in `tools/build/roster_extension_package.py`. It accepts
CPU-order program windows and explicit original/authorized resource payloads,
assembles the alternate state decoder and two separate extension entry gates,
and builds a single **in-memory preflight**, not a modified game ROM.

The preflight:

- hashes each supplied source region at the exact declared capacity and
  requires purpose-matched, nonoverlapping grants bound to those fingerprints;
  neither an unused-looking byte nor an evidence digest is ownership proof;
- checks the complete compact state row, every distinct script entry, and
  all banked script replicas using the existing script contract;
- requires six combat bundles, each with a 128-pointer page targeting exactly
  the supplied collision record starts, and all ten correctly sized attack
  rows; the collision page base and payload geometry must agree across the
  six windows;
- links the flip-aware atlas to explicit physical C32 tile reservations and
  verifies both source sprite-region fingerprints, normalized frame tile
  references and the orientation/palette SCB1 metadata fingerprint;
- checks cross-component overlap, known protected intervals, exact alignment,
  actual payload lengths, and reserved versus used bytes across the complete
  proposed layout; it lists missing auxiliary resource categories and
  machine-readable per-payload fingerprints.

The new original state gate takes D3.W as the one-based fighter identifier
and D0.W as the local state. Only the extension ID is allowed into the
previously qualified packed reader; accidental native or invalid IDs yield
D1=-1/A0=0. The independent collision gate accepts only that same fighter
ID and the 128 extension attack IDs (0xA00–0xA7F). It returns the banked
collision-record pointer or A0=0 and preserves the full D0, other registers
and SR. The existing native/system routes are deliberately outside these
entries. This does **not** retarget the game's existing masked readers,
prove any upstream producer can choose the extension, or establish native
gameplay timing.

### Original end-to-end MC68000 diagnostic

`tools/mame/roster_extension_package_bench.py` constructs an original
diagnostic image, builds its exact joint preflight, then installs only the
original marker data and blank/original synthetic graphics in that disposable
image. No commercial assets, executable gameplay scripts or game ROM
modifications are generated. The same assembled state/collision gates
specified by the package are called by the diagnostic CPU.

For each of the six combat selectors, the MC68000 verifies:

- bank-specific unchanged reference words before and after the extension
  accesses; no claim that these are native gameplay;
- all 384 local state entries through the state gate, returned class/pointer,
  and the first marker word at the exact selected script address;
- invalid local state indices and accidental native/out-of-range fighter
  identifiers at the extension state entry;
- all 128 extension attack IDs through the collision gate, including exact
  pointer and bank-specific original record marker; native/system attack
  IDs, out-of-range attacks and wrong fighter IDs must return zero;
- all 1,120 words in the ten bank-specific synthetic attack rows;
- stack pointer and sampled SR preservation at both entry gates, as well as
  the full D0 and valid fighter ID at the value return.

| Configuration | Positive cases | Wrong bank | Corrupted script | Wrong collision pointer |
|---|---:|---|---|---|
| AES / UniBIOS 4.0 | 9,900/9,900 | Rejected before first success | Rejected after 2 successful cases | Rejected after 392 successful cases |
| MVS / Euro | 9,900/9,900 | Rejected before first success | Rejected after 2 successful cases | Rejected after 392 successful cases |

MAME 0.276 and GNU binutils 2.44 were used; both BIOS ROM sets passed
`-verifyroms`. The diagnostic checks the **original synthetic** data format
and complete lookup chain, not animation execution, actual collision effects,
sprite rendering in this integrated fixture, game performance or physical
hardware. The separate pixel-equivalence test from phase 7 is still the
evidence for the flip atlas.

### Joint test footprint (not a complete character estimate)

| Region | Synthetic payload bytes |
|---|---:|
| Fixed 68000 | 1,158 |
| Combat bank 0, 2, 3, 4, 5 or 6 | 2,880 each |
| Six combat windows total | 17,280 |
| Two synthetic C32 tiles | 256 |
| Total | 18,694 |

The fixed subtotal includes 896 bytes of packed indexes/dictionary, 124
bytes of assembled value decoder, 24 bytes of state entry gate, 50 bytes
of collision gate, and 64 bytes of original fixed script-marker payloads.
The 112 original script payloads (16 fixed and 16 per combat window)
are **markers**, not executable animation sequences. Each combat window
also holds 512 collision-pointer bytes, 2,240 attack-row bytes and 64
collision-record bytes. The exact fixed block set packs geometrically
within the historical six candidate capacities, but the diagnostic uses
artificial addresses and **does not establish real ROM ownership**. The
real character may need substantially larger script/graphics/record payloads.

A further seven auxiliary-resource categories are still absent from the
original test package: portrait/selection, palette, body collision, input
commands, CPU AI, audio/dispatch, name/victory/ending data. Actual game
producer routing, masked native collision consumers and runtime qualification
remain unproven, as do all real resource reservations.

The 34 source-test scripts (353 tests) pass, including the 15 new
cross-component and original diagnostic tests. The new tests also pass with
Python optimization enabled. The [joint preflight and emulator report](evidence/roster-id20-extension-package-2026-12-19.json)
records exact region accounting, synthetic payload fingerprints, negative
controls and test counts.

Reproduction:

```sh
python3 tools/build/test_roster_extension_package.py
python3 tools/mame/test_roster_extension_package_bench.py
python3 tools/mame/roster_extension_package_bench.py --mame /usr/games/mame \
  --binutils-prefix m68k-linux-gnu- --bios-dir /path/to/roms \
  --out /path/to/new-extension-package-bench
```

Production game code, IPS kit and released exports remain unchanged. The
extension remains disabled until all real resources and their ownership,
producer-side dispatch and actual gameplay regressions are qualified.

## Phase 9: compact original animation and event VM, banked capacity screen (2026-12-19)

The earlier package verified pointers and marker reads, not animation
execution. `tools/build/roster_animation_codec.py` now compiles **original
or authorized logical animation data** into two lossless formats. Neither
format is the historical game's animation/script ABI. The extension is
still disabled and there is no production dispatch to this VM.

A state has one or more cues, an explicit successor and optional sparse
event rules. Each cue contains four bytes: duration (1–255 ticks), pose ID,
body-collision ID and attack ID (0–127, or 255 for no attack). The compiler
rejects missing resource indices, zero durations, ambiguous event rules,
unreachable states, and states with no graph path back to idle. The event
input is an abstract 8-bit event, **not** a directional-input recognizer.
The four-byte state directory holds a 16-bit stream offset, cue count and
successor. Both formats reuse identical timelines, contained subsequences
and matching aligned suffix/prefix runs; the indexed format also uses a
byte-indexed cue dictionary. The inline variant supports more than 256
distinct cues. The compiler checks complete lossless reconstruction and
counts alignment padding. The CPU routine validates cursor and event
bounds, applies a matching command first, returns the cue for the current
tick, then advances the cursor, including automatic successor transitions.

The original 68000 ABI is D0.W state, D1.W frame, D2.W elapsed ticks and
D3.W logical event (zero-extended inputs); D0–D2 contain the next cursor,
D4 contains the cue and carry denotes validity. Invalid input leaves the
cursor unchanged and clears carry; a legitimate all-ones cue is therefore
not confused with rejection. D5/D6, A0/A1 and CCR are scratch, D3 is
preserved. The tables must be in the same fixed window or selected bank;
the caller is responsible for a valid immutable ROM placement and bank.
The helper itself does not switch banks, mask interrupts or hook native
routes. No actual pose/body/attack semantics are inferred from the IDs.

### Footprint and timing in the original diagnostic

The artificial dataset has 29 logical states, 29 event rules and 394 cue
occurrences before sharing. The unshared inline data-only footprint is
1,808 bytes. Actual assembled footprints are:

| Layout | Data | VM code | Total |
|---|---:|---:|---:|
| Shared inline cues | 528 B | 194 B | 722 B |
| Indexed cue dictionary | 422 B | 210 B | 632 B |

The indexed version saves 90 bytes including its executable code, or 12.5%
against the already shared inline version; its data is 76.7% smaller than
the unshared inline data. Those ratios are specific to this original
diagnostic and must be remeasured on real authorized data. MAME sampled
cycles across the JSR-to-return interval (first case of each fixed group)
were identical in both BIOS profiles:

| First sampled case | Inline | Indexed |
|---|---:|---:|
| Valid tick, no event | 434 | 476 |
| Invalid state | 78 | 78 |
| Command transition | 688 | 772 |

The extra lookup increases extension-path latency. These are sample
measurements, not worst-case timings or frame-rate results for the game.

### Why use the six combat banks

The phase-8 synthetic package contains 1,158 fixed bytes and 2,880 bytes
per combat bank. Conservatively adding all five indexed VM blocks yields
1,790 fixed bytes, larger than the six historical candidate runs totaling
1,348 bytes. Exact indivisible-block packing rejects that layout. Replicating
the VM and all its data at the same CPU-relative locations in each of the
six combat banks adds 632 bytes/window (3,792 bytes total). The combined
3,512 bytes/window fits geometrically within the 21 previously screened
common candidate runs totaling 14,356 bytes/window. **Zero bytes are
confirmed owned.** The original diagnostic locations are deliberately
artificial; the test does not discover valid production locations or
qualify the bank selection of a real caller. The phase-8 marker allocation
was retained in this conservative comparison, not replaced with speculative
native script data.

### MAME runtime qualification

The diagnostic executes both variants in fixed ROM, and the indexed VM
with its data replicated in all six combat banks. It checks every valid
cursor for no event, each matching event and a nonmatching event; rejects
nine invalid cursors or events; compares a 95-tick carried-register trace
against the uncompressed reference; checks D3 and stack preservation.
For banked runs a bank-specific sentinel is read before each group.
A negative control changes the actual idle cue's pose in installed ROM
and must fail the first case. Both BIOS sets passed MAME `-verifyroms`.

| Configuration | Fixed indexed | Fixed inline | Six-bank indexed | Corrupted cue |
|---|---:|---:|---:|---|
| AES / UniBIOS 4.0 | 2,537/2,537 | 2,537/2,537 | 15,222/15,222 | Rejected at first case |
| MVS / Euro | 2,537/2,537 | 2,537/2,537 | 15,222/15,222 | Rejected at first case |

All 370 tests from 36 source-test scripts pass, including the above 17
new codec/bench source tests, which also pass under Python `-O`.
The joint package now explicitly reports every opaque auxiliary category
as **unqualified**, even when bytes were provided and correctly reserved.
This prevents presence from being mistaken for semantic validation.

See the [animation VM evidence](evidence/roster-id20-animation-vm-2026-12-19.json)
for the exact source-test counts, ROM/VM fingerprints, bank and guard case
counts, timing samples and capacity comparison.

Reproduction:

```sh
python3 tools/build/test_roster_animation_codec.py
python3 tools/mame/test_roster_animation_bench.py
python3 tools/mame/roster_animation_bench.py --mame /usr/games/mame \
  --binutils-prefix m68k-linux-gnu- --bios-dir /path/to/roms \
  --out /path/to/new-animation-bench
```

This is a functioning **original diagnostic VM**, not a playable new
fighter. Actual graphical poses, collision geometry, commands, AI, palette,
audio and name/selection/ending resources, verified ownership, producer
routing, and game-level regression tests are still required. No game ROM,
IPS kit, original game assets or production release exports were modified.

## Phase 10: bounded command lookup and performance regression gates (2026-12-19)

The phase-9 linear command scan can examine all 255 rules on a single tick.
A first experiment using a pure binary search was rejected: the AES normal
fixture's first command cost 790 rather than 772 cycles, and a late
elapsed-input rejection cost 390 rather than 118 cycles. It also slowed
an early original-order command from 916 to 1,182 cycles. These positive
functional tests alone were insufficient to qualify that experiment.

The revised opt-in command path preserves the first **eight** rules in
original order and sorts only the remaining unique unsigned 16-bit
(state,event) keys. The first eight use the original short linear path;
the remainder uses a halving search interval. Zero-event ticks reuse the
already checked cue duration instead of extracting it twice. The original
linear default and its indexed/inline machine-code fingerprints are
unchanged. No native game call site points to either VM.

Use `encode_searchable(animation, indexed=True)` with
`assembly(packed, ..., search='binary')` for the hybrid format. The
compiler rejects a duplicate key across either portion, an out-of-order
tail, a missing/invalid event or target, malformed table sizes and
nonzero padding. The normal and maximum original fixtures retain their
exact previous data footprint. The optional helper is 264 bytes rather
than 210, and the normal total is **686 bytes rather than 632**:
54 extra bytes per window, or 324 total across six replicas. The
conservative combined phase-8 package plus VM is 3,566 bytes per bank;
the prior 14,356-byte/window historical candidate subset still admits an
exact block-size packing. The fixed candidate subset still fails. No
candidate has been established as freely owned in the real ROM.

### Measured extension-path performance

Both MAME 0.276 BIOS profiles yield the same first-case JSR-through-return
measurements. The normal fixture has 29 rules; the stress fixture has
the maximum 255 rules and 256 states. Every sampled case is no slower in
the final hybrid variant; the automated gate rejects any sampled increase.
These are measurements of original **diagnostic** VM calls, not the
game's original animation ABI or a whole-frame CPU guarantee.

| Case | Normal linear | Normal hybrid | Max. linear | Max. hybrid |
|---|---:|---:|---:|---:|
| No event | 476 | 440 | 522 | 486 |
| First command | 772 | 772 | 772 | 772 |
| Middle sorted key | 1,628 | 1,474 | 7,930 | 2,060 |
| Last sorted key | 916 | 916 | 9,962 | 1,836 |
| Low absent key | 2,082 | 1,398 | 14,524 | 1,880 |
| High absent key | 1,542 | 1,278 | 9,726 | 1,702 |
| Invalid state | 78 | 78 | 78 | 78 |
| Invalid frame | 98 | 98 | 98 | 98 |
| Invalid elapsed | 118 | 118 | 118 | 118 |
| Invalid event | 138 | 138 | 138 | 138 |
| Last frame tick | 522 | 486 | 522 | 486 |

The largest **sampled** stress-case reduction is 87.1%, from 14,524 to
1,880 cycles, not a frame-rate improvement. The largest observed hybrid
sample is 2,060 cycles. The independently checked host key model enumerates
all 65,536 keys for each of the 29-rule, 255-rule, zero-rule and one-rule
tables (262,144 keys in total). The maximum key comparisons observed are
13, 16, 0 and 1 respectively; the lookup has an eight-rule prefix and at
most eight binary-tail comparisons, not 255 linear comparisons. Those
bounds are on comparisons, not exact CPU-cycle WCET.

### Strict MC68000 and prior-reader regression results

The strict diagnostic checks full D0–D3 results, D7, A2–A6 and stack
preservation. It exercises maximum valid state/pose/body/attack and
frame/duration fields, word-sized invalid inputs, deterministic random
events, representative exhaustive event sweeps, a 1,024-tick carried
cursor trace and bank sentinels before and after each bank group.
A separate negative control corrupts the installed command's target;
the oracle rejects the second call after the unchanged no-event call.

| Original diagnostic | AES | MVS |
|---|---:|---:|
| Normal, linear | 13,166 | 13,166 |
| Normal, hybrid | 13,166 | 13,166 |
| Maximal fields, linear | 8,016 | 8,016 |
| Maximal fields, hybrid | 8,016 | 8,016 |
| No-command hybrid | 1,708 | 1,708 |
| Single-command hybrid | 1,708 | 1,708 |
| Normal hybrid (six combat banks) | 78,930 | 78,930 |
| Wrong command target | Rejected | Rejected |

All 249,420 positive cases pass across AES and MVS. In addition the
old state-reader and extension guard diagnostic reruns pass 189,984
cases, and the original phase-8 joint package diagnostic passes 19,800
positive cases; all original negative controls still reject. Every
prior reader fixture and program hash and every sampled reader cycle
count were identical to the already committed evidence. The phase-8
package's eight original fixture/program hashes also match exactly.
The default phase-9 indexed and inline assembled code hashes remain
identical. All 383 source tests in 38 scripts pass; 13 new tests
also pass under Python optimization.

The [machine-readable performance and non-regression report](evidence/roster-id20-dispatch-performance-2026-12-19.json)
records the results and exact fingerprints. Reproduce the new original
diagnostic with:

```sh
python3 tools/mame/test_roster_animation_performance.py
python3 tools/mame/roster_animation_performance.py --mame /usr/games/mame \
  --binutils-prefix m68k-linux-gnu- --bios-dir /path/to/roms \
  --out /path/to/new-performance-bench
```

This does not activate the new fighter or qualify an actual production
asset, ownership grant, high-level producer or physical hardware.


### Actual published-game baseline and future regression comparison

In addition to the original diagnostics above, the user's supplied WHP
version A was available for a private rebuild of the **unchanged** published
release. The existing kit SHA-256, 24 component fingerprints, standard NEO
and C32 NEO fingerprints matched the published manifest. All existing
exports compared against the MAME output, and MAME
`-verifysoftware neogeo` accepted the result. No ROM or exported game
archive is included in this commit.

On the published game (ID 20 disabled), the selected Normal/Death Match
menu, two-player, timeout, join, natural Normal match, selected stage/trap
and standard/Turbo decor scenarios passed **38/38** on the two profiles.
Eighteen of those are floor-observer replays (18,378 observed frames);
the largest sampled absolute floor offset is 8 px, with zero frames over
8 px and zero observed out-of-table writes. Jungle 0x18 passed all four
of its standard/Turbo floor replays (AES 5/5 px, MVS 7/8 px maximum).
This does not replace the complete arena matrix or physical hardware tests.

Thirty actual combat replays of five existing special moves (both
profiles, Normal and Death Match 0x16/0x18) reached their expected attack
state and passed their functional gates. Each captured 358 active
video frames. Importantly, **a functional PASS is not a cadence PASS**:

| Real release replays | Count | Missed game updates / observed video frames |
|---|---:|---:|
| Normal | 10 | 0 / 3,580 |
| Death Match 0x16 | 10 | 21 / 3,580 |
| Death Match Jungle 0x18 | 10 | 60 / 3,580 |

Kidd Shark Upper is the worst sampled case: 9/358 missed updates on AES
and 7/358 on MVS in 0x16, and **20/358 on each profile on Jungle** (55.879
game updates/s in this replay, versus the 59.185606 Hz video timing).
Seventeen of the 20 Jungle misses were classified as VBlank-wait misses
by the existing observer; this is a measured correlation, not a proven
root cause. Both Jungle Shark Upper replays were repeated separately;
both again observed 20 missed updates, and every comparison metric
passed the strict matched baseline gate. This is a reproducible residual
problem in the released game, not a regression introduced by phase 10.

The [published game baseline](evidence/roster-id20-published-game-baseline-2026-12-19.json)
contains the release/export hashes, scenario results, 30 combat metrics
and two repeated replays. The new
`tools/mame/compare_combat_baseline.py` rejects missing or duplicate
scenarios, changed emulator/replay configurations, incomplete/failed
replays, changed expected execution and any increase in missed/double
updates, missing video IRQ acknowledgements, missed special updates, or
p95/max update-offset cycles. The baseline is a **regression ceiling**,
not permission to leave existing slowdowns unresolved. The default
requires every baseline scenario; an explicitly requested subset is
labelled as such.

To qualify a later candidate, run the existing
`test_combat_performance.py` with `--frames 360`, five cases
(`kidd-ship`, `kidd-upper`, `zeus`, `neo-dio`, `dragon`), both
profiles `aes:unibios40` and `neogeo:euro`, player 1 attacking a guarding player 2,
Normal and Death Match 0x16 in one report and Death Match 0x18 in another.
Use the same MAME version and no Turbo movement overrides. Compare them:

```sh
python3 tools/mame/compare_combat_baseline.py \
  --baseline docs/evidence/roster-id20-published-game-baseline-2026-12-19.json \
  --candidate /path/to/normal-and-dm16/results.json \
  --candidate /path/to/dm18/results.json \
  --out /path/to/combat-comparison.json
```

All game tests above exercise the already released program, not a new
fighter build. The unchanged IPS, production source, exports and software
catalog are retained. The next actual integration must supply original
authorized resources, prove memory ownership and producer-side dispatch,
then pass these same matched combat and graphics regressions.

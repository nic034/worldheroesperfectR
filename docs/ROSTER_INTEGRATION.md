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

Phase 2 release audit: static checks PASS, 254 unit tests PASS (68 new tests also pass with `python -O`), version A rebuild PASS with the published NEO fingerprints and ROM contents matching. ZIP container hashes can vary with archive metadata.

No new MAME run is claimed for this source-only preflight. Existing gameplay
remains the published 19-fighter build.

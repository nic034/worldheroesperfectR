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

Release audit: static checks PASS, 186 unit tests PASS (43 new tests also pass with `python -O`), version A rebuild PASS with all output fingerprints matching.

No new MAME run is claimed for this source-only preflight. Existing gameplay
remains the published 19-fighter build.

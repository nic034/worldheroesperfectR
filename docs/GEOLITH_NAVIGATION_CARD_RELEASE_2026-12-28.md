# Geolith field fixes — December 28, 2026

This targeted release follows the [audio fault investigation](GEOLITH_AUDIO_WARM_RESET_2026-12-28.md)
and retains the December 20 compact banking/raster layout. It does not declare
the historic combined floor/raster regression gate resolved.

## User-visible changes

- Hanzou (ID 2): Down now selects Zeus (ID 17). Zeus: Up returns to Hanzou.
  Fuuma (ID 7) still reaches Zeus with Down. All other direction-table entries,
  portrait positions and fighter assets are unchanged.
- In MVS the game-level card eligibility check rejects the card save UI.
  The emulator card device and BIOS-controlled card operations are not
  disabled globally; MVS backup RAM is unaffected. AES still offers card saves.
- The Z80 system command 03h calls a small fixed-ROM wrapper that retains
  native bank setup and copies the existing RAM extension before the IRQ/FF
  cleanup can invoke it. Normal initialization still reloads it. This prevents
  the post-BIOS NMI lockout, rather than forcing the channel mute mask off.

## Exact release scope

| Payload | Actual changed bytes |
|---|---:|
| Fixed P1 (card eligibility + two direction entries) | 3 |
| M1 (Z80 driver code only) | 5 |
| P2, S1, V-ROMs, C-ROMs | 0 |

The exact source-equivalent standard baseline was regenerated from the user's
existing assets and pinned IPS material; matching audio components were copied
from the supplied C32 image, not resynthesized. Standard predecessor SHA-256:
`de9036a08e08afab7b99675f50b4e779eb4414639a58315f0830e7d9e2832b3a`.
The new standard SHA-256 is
`b7e97e1ff7183747e6770a31ffb29346f76850b87c5600f825cce6451f6716c3`;
new C32 is
`c85044f01811bc802bfb4343e487c09496764b226c0090c16a90d91cd8258b09`.
They differ from their respective predecessors by the same eight bytes.
See [current kit fingerprints](PATCHER_VALIDATION.md#current-compact-kit).

The existing `base.zip` and C32 program overlay are preserved exactly.
The final IPS stage only updates P1/M1 records and fingerprints; the script
`tools/build/repack_geolith_fix.py` reproduces the package from the pinned
December 20 IPS archive. All existing patcher export options are retained.
The historical legacy source-builder XML under `hash/` and `dist/` is
intentionally unchanged; the released compact MAME XML is in `patches/`
and in the patcher's OUT folder.

## Patch kit verification

Independently supplied legacy A and MAME B inputs both passed all 48/48
component steps. Both generated the same 24 chip payloads and exact same
standard/C32 NEO fingerprints as the live-tested candidates. BackBit and
Darksoft outputs matched the MAME program, sound and all sixteen sprite
chips at the data level; MAME 0.276 accepted both software sets. The archive
static audit and 421 ROM-free unit cases passed. Physical flash cartridges
were not tested. See [the reproduction utilities](../tools/geolith/README.md).

## Live Geolith 0.5.1 results

Geolith commit `b165a0dfbfcb3b048f6da3f61cbeab2cc57f9a43`, compiled locally.
Instrumented the native cursor write counters and ordinary input callbacks,
then issued actual joypad inputs. No writes to game RAM were performed in the
selector scenarios. Checked actual cursor ID and native selector writes after
each move, and that the other player's cursor had not changed. The 19-node
direction graph is strongly connected from every character before and after
the two-entry change.

| Layout | Configuration | Edges observed | Zeus selected and combat reached |
|---|---|---:|---:|
| Standard | AES J1 | 76/76 | PASS |
| Standard | AES J2 | 76/76 | PASS |
| Standard | MVS J1 | 76/76 | PASS |
| Standard | MVS J2 (versus) | 76/76 | PASS |
| C32 | AES J1 | 76/76 | PASS |
| C32 | AES J2 | 76/76 | PASS |
| C32 | MVS J1 | 76/76 | PASS |
| C32 | MVS J2 (versus) | 76/76 | PASS |

Total: **608/608 requested directed edges**, in addition to movement used to
reach each source node, and eight target-selection-to-combat runs. The
historical MVS J2 solo-credit limitation is not claimed solved.

For standard-layout audio tests, two losses were accelerated by writing the
KO sentinel to player life. After Game Over, the next combat was initiated
via actual joypad events; audio was observed only through aggregate PCM sample
counts, not recorded. The card was enabled except where indicated.

| System | Region | Card | Game DATA SAVE | Save command | Second combat / audio |
|---|---|---|---|---:|---|
| MVS | Europe | On | No | 0 | PASS |
| MVS | USA | On | No | 0 | PASS |
| MVS | Japan | On | No | 0 | PASS |
| MVS | Europe | Off | No | 0 | PASS |
| AES | Europe | On | Yes | 1 | PASS |
| AES | USA option | On | Yes | 1 | PASS |

The final Z80 NMI indication was enabled in every run; subsequent complete PCM
windows were nonzero. The two western AES region settings map to the same
European AES BIOS in this tested core, so distinct western AES BIOS binaries
are not independently qualified. The original C32 failure and stock control
are detailed in the [fault investigation](GEOLITH_AUDIO_WARM_RESET_2026-12-28.md).
The reported cold USA/EU silence was not reproduced. A [separate cold-start/mute gate](GEOLITH_COLD_AUDIO_GATE_2026-12-28.md) later passed 36 profiles, including Western Death Match and Turbo first-fight checks, without changing the IPS release.

[Machine-readable aggregate test evidence](evidence/geolith-navigation-card-2026-12-28.json).

## Limits

Navigation tests used live game inputs; audio reset trials are directed
Normal-mode loss transitions, not complete natural-play campaigns. The
specific reporter's Geolith version and BIOS dump are unknown. Full Death
Match/Turbo audio coverage, physical consoles and cartridges, MiSTer audio
and the known 12/28 px critical raster faults remain open. No full game
ROMs, recordings or BIOS files are distributed with this change.

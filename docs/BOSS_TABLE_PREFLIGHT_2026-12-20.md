# Native boss table preflight for the current release

`tools/build/boss_table_audit.py` reads the `whpdm.zip` reconstructed by the
current IPS kit. It accepts only the pinned compact P1/P2 pair, checks all
native class and script pointers, all ten attack directories and collision
pointer geometry across the Normal window and five Death Match windows, then
reports the rows for the three unlocked bosses. It does not emit a ROM.

```sh
python3 tools/build/boss_table_audit.py OUT --report work/boss-table-audit.json
```

With the final P1/P2 SHA-1 pair supplied as an in-memory pin, the static
audit returned `STATIC_TABLE_GEOMETRY_PASS` on the kit's independent
stock-source A and B reconstructions. Their JSON reports were byte-identical.
The final P1 SHA-256 is
`1a322c8b03c576af80ea4234f742ac57314d437d8dab92e0bcc24d7f89fabd06`;
P2 SHA-256 is
`5da46d7101ed44fd7c6f6465db20ec20c2079955ce3909f4ce1cba3174235ff8`.
The direct command above will accept the final kit only after the tracked
`RELEASE_PROGRAM` SHA-1 pin is updated.

| One-based game ID | Fighter | Native class entries | Fixed / banked script pointers | Selector position |
| ---: | --- | ---: | ---: | --- |
| 17 | Zeus | 384 | 378 / 6 | `70009200` |
| 18 | NEO-DIO | 384 | 378 / 6 | `9800c800` |
| 19 | Son Gokuu | 384 | 378 / 6 | `98005c00` |

For each boss, all ten native attack-row pointers and 128 collision pointers
are present in each of the six combat windows. The audit checks the complete
directory geometry, then fingerprints the three boss rows. Each boss has six
banked animation script pointers at states `0xB3`, `0xB7`, and `0xC8–0xCB`.
Their contents differ by active bank, as intended for Death Match hazards;
a pointer into this range is not independently safe in every bank.

The audit found the expected boss-specific trap signatures in the
reconstructed program bytes: the saw and spike banks immediately transfer
states `0xB3/0xB7` to native WHP reaction states because these WHP-only
fighters have no WH2 projection artwork. The shared flame bank contains
scripts for `0xC8–0xCB`. For lightning, states `0xCE/0xCF` use each boss's
existing `0xBE/0xBF` class and script pointers. The audit compares these
bytes with hardcoded signatures; it does not read the assembly source or
observe trap collisions.

This preflight does **not** establish CPU AI behavior, ending/quote
dispatch, complete campaign behavior, boss mirror matches, or every reachable
script state. Separate dispatch and MAME matrix checks cover some of those
paths; this structural pass is not a dynamic gameplay qualification.

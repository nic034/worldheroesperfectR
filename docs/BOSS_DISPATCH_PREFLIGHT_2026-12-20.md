# Boss AI and ending dispatch preflight

`tools/build/boss_dispatch_audit.py` reads a pinned compact `whpdm.zip` and
checks the three unlocked native boss routes without writing a ROM. It passed
on the oil-guard release, the Death Match campaign-reset candidate,
the separate Zeus credits-fallback scratch image, and the synchronous
ending-handoff scratch image. It also passed the source-identical Jack camera
reset candidate (P1 SHA-256
`1a322c8b03c576af80ea4234f742ac57314d437d8dab92e0bcc24d7f89fabd06`,
P2 SHA-256
`5da46d7101ed44fd7c6f6465db20ec20c2079955ce3909f4ce1cba3174235ff8`).
The Zeus length-neutral
opcode replacement is CPU `$2011C: 4EB9` (JSR) → `4E75` (RTS); only CPU byte
`$2011D` changes (`B9` → `75`), at raw P1 chip offset `$2011C`. The candidate
P2 SHA-256 is
`5da46d7101ed44fd7c6f6465db20ec20c2079955ce3909f4ce1cba3174235ff8`.
The scratch P1 SHA-256 is
`27f096dedf5bb821955e547d13883961b15500dbc7f2c3faced3bba35455e186`.
The separate synchronous handoff P1 SHA-256 is
`3fbc5b6981b28033a9bebc6b9ff474088a67a0bf851a48d861636ad773daaa44`.

```sh
python3 tools/build/boss_dispatch_audit.py OUT --report work/boss-dispatch.json
```

The native CPU-pattern reader at `$201C36` loads the one-based fighter ID from
`$6004(a5)`, subtracts one, and reads one of 19 pointers at `$201DA6`. This
uses the active actor pointer, so the lookup is structurally side-neutral.
The three boss entries and their 2,268-byte rows are unchanged across Normal
and all five Death Match combat banks:

| ID | Fighter | AI pattern row | 256 pattern offsets within row | Ending entry |
| ---: | --- | ---: | --- | ---: |
| 17 | Zeus | `$21E3E0` | yes | `$2011C` |
| 18 | NEO-DIO | `$21ECBC` | yes | `$296A0` |
| 19 | Son Gokuu | `$21F598` | yes | `$2A07E` |

The Normal window uses the native `$200292` AI vector and unmodified
`$201CA8` step. Each Death Match bank routes `$200000` through `$2F9110`
back to the native AI, and `$201CA8` through the source-defined `$2F908A`
movement filter. This establishes table bounds and matching machine words,
not whether every CPU move or both controller sides behave correctly.

The fixed Normal ladder has eight opponent orders at `$110FE`. All place
Zeus and NEO-DIO in slots 10 and 11, on stages `$0A` and `$0B`. If Zeus is
the selected player, the native mirror substitution at `$11072` selects one
of IDs `6, 2, 2, 7, 7, 6, 11, 7` according to `$305D`. The selected Zeus
pilot observed index 4 → ID 7, matching the table. The ID-18 final slot
explicitly bypasses that substitution and permits a NEO-DIO mirror.

The post-win routine at `$11F88` enters game state 7. Its fixed handler
`$10840` compares `$6216(a6)` (RAM `$10E216`) with 12: below that it calls
`$1CEBA` for the next match; at 12 it calls `$20028` for the selected
fighter's ending and `$2AC98` for the shared credits. `$20028` chooses the
winning player's side through `$414E(a6)`, then indexes 19 fixed-ROM ending
entries at `$2009C`. The credits montage at `$2B189` contains each fighter
ID 1–19 exactly once. The existing Death Match `$FF2C` trap has a bank-exit
relay at `$2F9B88` for later Game Over handling.

The synchronous candidate retargets the six-byte fixed P1 call at `$108F4`
to `$2011E`. Zeus's new RTS at `$2011C` makes the following interactive
preview body unreachable through either pointer that targets its entry.
The current 26-byte replacement at `$2011E` checks that the bank selector in RAM
`$105F02` is at least 2, calls the existing `$2F9B8E` bank-exit routine if
so, clears the stale Death Match camera-layer flag at RAM `$10820E`, then
invokes native `$20028` and returns to the unchanged shared-credit
call at `$108FA`. Both the helper and call site are length-neutral. An exact
P1 contract rejects changes to the old preview body and following four-byte
prologue, ending pointer and call
sites. The static audit checks the bank-exit code in all five compact Death
Match banks and the bank-0 resource words `002F:F130:002F:F14C` at CPU
`$2F7A40`; no Death Match bank has that signature.

## Runtime defects found while extending the matrix

- On the campaign-reset candidate, an AES Death Match Hanzou run completed
  twelve accelerated wins and entered state 7 at frame 33,735 with bank 2
  still selected. Ending and staff-credit snapshots at offsets 2,000, 5,000
  and 8,500 contain persistent multicolour diagonal fragments absent from the
  Normal ending. The bank stayed 2 through the credits and Game Over screen.
  With the synchronous helper scratch, strict AES and MVS Hanzou pilots each
  completed 12/12 accelerated wins, verified the mapped bank-0 signature on
  the first stage `$1F` write at PC `$21780`, and reached clean ending art,
  staff credits, ADK card, Game Over and title with zero native CPU exceptions.
  An AES breakpoint at `$108F4` recorded A6=`$108000`, selector 2, game state
  7 and streak 12 immediately before the handoff.
- On the same candidate, an AES Normal Zeus run completed all 23 accelerated
  round wins, including the native substituted opponent. It stayed in state 7
  for more than 13,545 frames on the last arena without reaching credits or
  Game Over. The Zeus ending entry `$2011C` enters a special loop that polls
  `$10FD98` button bit 4; unlike the ordinary fighter endings, it has no
  automatic exit in this replay. The scratch opcode replacement makes that entry
  return to the shared credits. Its AES and MVS pilots reached stage `$1F`,
  clean staff credits, Game Over and title after 23/23 accelerated round wins,
  with zero native CPU exceptions. This is a fallback to common credits, not
  character-specific artwork. The synchronous helper scratch repeated the
  23/23 Zeus route on AES and MVS and the 23/23 Hanzou route on AES, with
  zero native CPU exceptions and the expected Game Over/title transitions.
- AES Normal pilots for selected NEO-DIO (ID 18) and Son Gokuu (ID 19) each
  completed 23/23 accelerated round wins with zero native CPU exceptions.
  Inspected snapshots show their own ending art and dialogue, staff credits
  and clean Game Over screens. These observations cover AES only; the MVS and
  Death Match endings for those selected bosses remain separate checks.
- The asynchronous B2_VBL bank-exit scratch removed the ending fragments but
  changed Jungle MVS Turbo raster timing: two complete alternate-start
  replays peaked at 10 and 13 pixels against an 8-pixel gate. That variant
  was rejected. The synchronous helper with the old VBL bytes passed the
  same starts at 5 pixels, with all nine sampled checkpoint hashes matching
  the no-VBL campaign-reset reference in each replay.
- The first synchronous helper left Jack ID 15 frozen on the ROUND BONUS
  overlay after 12/12 accelerated Death Match wins on both AES and MVS. A
  forced final stage `$15` and a sprite-pool reset did not change this. At
  Jack's `$28A66` drawing call, an AES Normal replay had camera word
  `$10820E=0000` and reached `$28A6E` in the same frame; the Death Match
  replay had `$10820E=0010`, entered `$16A32→$16A44` and did not reach
  `$28A6E` during the probe. Their sampled layer pointers matched after the
  stage `$1F` load. Clearing only that word in a RAM control made Jack reach
  the scripted countdown and credits. The current 26-byte fixed helper clears
  it only after a Death Match bank exit. Strict AES and MVS Jack pilots on
  that ROM each completed 12/12 accelerated wins, verified bank 0 at stage
  `$1F`, and reached credits, Game Over and title with zero CPU exceptions.
  The wider ending-image comparison is tracked by the campaign matrix.

The static preflight does not identify the victory-quote text selector, prove
CPU AI behavior, or qualify rendered endings, music or hardware. Keep the
corresponding complete-matrix roadmap items open until the emulator runners
and physical checks establish those results.

## Space check for the ending-bank relay

The 27-entry Death Match TRAP table occupies `$2F8800–$2F88D7`, followed by
its required eight-byte zero terminator; fixed sound/trap entrypoints begin
at `$2F88E0`. The apparent shared `0xFF` runs at `$2047B4–$2047D9` and
`$204844–$204869` are embedded in repeated native data tables. Multiple
absolute pointers in the Death Match banks target `$204854`, inside the
second run. The eight `0xFF` bytes at `$2A10D6–$2A10DD` sit between indexed
script records addressed at `$2A10D4` and `$2A10E0`. These runs are not
qualified as code caves. The compact bank also contains a live raster shim
at `$2F88F8`, so scanning the TRAP table past its terminator is unsafe. The
selected fixed-P1 preview body `$2011E–$20137` has no discovered direct
entry or pointer after Zeus's `$2011C` RTS; the other 18 ending entries and
the 19-pointer table remain byte-identical in the pinned helper scratch.

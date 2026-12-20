# Accelerated combat result matrix (20 December 2026)

## Scope and method

The outcome bench selects each of the **19 currently playable fighters** on
both human controller sides, under AES UniBIOS 4.0 and MVS Euro. It runs Normal
and Death Match win, loss, draw and Time Over loss cases. It separately runs a
Death Match saw-trap loss for each fighter and side. This first set yields
`19 × 2 × 2 × (4 + 4) = 608` non-trap cells and
`19 × 2 × 2 = 76` trap cells: **684** meaningful result cells. A complementary
bench adds Time Over wins in both modes (`152` cells) and saw-trap wins in
Death Match (`76` cells). The qualified two-direction cause matrix is thus
`19 × 2 × 2 × (5 Normal + 7 Death Match) = 912` cells. Trap results are Death
Match only. This is a result-path matrix, not an ordered 19-by-19 matchup or
full-campaign matrix.

The bench starts an actual two-player fight using controller inputs. A gated
character-selection write tap assigns the requested game ID to J1 or J2 and
assigns ID 16 as the other fighter (ID 1 when testing ID 16). The scripts
verify the selected IDs, controller side, game mode, live combat state and
program bank in the emulated machine. Each fixture waits for **120 consecutive
active combat frames** before changing life, fall count or the timer. It never
writes the native result or loser flags.

| Outcome | Fixture after the combat gate | Required native evidence |
| --- | --- | --- |
| Win / loss | Set the victim's life to `FF`; set falls to 2 in Death Match | Correct loser and result; two rounds in Normal, one result in Death Match |
| Draw | Set both lives to `FF`; set both falls to 2 in Death Match | Draw loser code; a fresh round in Normal or Death Match draw result |
| Time Over loss / win | Set the selected fighter's or opponent's life to `40`; set the timer to 1 | Timer ticks to zero natively, then the expected loser/result |
| Saw-trap loss / win | On an actual stage `0x16` saw attack `0x0993`, set the selected fighter's or opponent's life to 5 and falls to 2 | Native trap damage 10, KO, third fall, expected loser/result |

Normal cases validate the native stage ID range and bank 0. Non-trap Death
Match cases use trap-free stage `0x1C`, bank 2; trap cases use stage `0x16`,
bank 3. This deliberate stage selection isolates result routing. The fixture
also observes the post-result phase and records a final state; the separate
audit rejects a final title/reset phase. A successful result here does **not**
prove that a later campaign fight or ending completes.

## Reproducible inputs and evidence

The initial sweep uses MAME 0.276 and the published compact OilGuard kit under
`work/release-prep/qa_A/OUT/`. P1 SHA-1 is
`7254d41c9351beabc21aaf56396b4f44b29f0cd3`; P2 SHA-1 is
`6d4a61d23c5e6cbf96e8b9f2c03fca9815d2a4ff`. The scripts pin those
program hashes and the compact 24-chip geometry. Their manifests record the
entire ZIP, software-list XML, BIOS and MAME executable hashes; resume requires
an exact match. The per-cell directories contain the MAME log,
SHA-256 and a machine-readable verdict. The manifest and summary are under
`work/matrix-outcome/full608/` and `work/matrix-outcome/full76-trap/`.

```sh
python3 tools/mame/test_outcome_matrix.py \
  --rom work/release-prep/qa_A/OUT --bios-dir work/mame-roms/bios \
  --mame work/mame-0.276/mame --output work/matrix-outcome/full608 --jobs 3
python3 tools/mame/test_outcome_trap.py \
  --rom work/release-prep/qa_A/OUT --bios-dir work/mame-roms/bios \
  --mame work/mame-0.276/mame --output work/matrix-outcome/full76-trap --jobs 1
python3 tools/mame/audit_outcome_matrix.py \
  work/matrix-outcome/full608 work/matrix-outcome/full76-trap \
  --ordinary-retest work/matrix-outcome/retest-f02-p1-dm-loss-attempt1 \
  --ordinary-retest work/matrix-outcome/retest-f02-p1-dm-loss-attempt2 \
  --ordinary-retest work/matrix-outcome/retest-f12-p1-dm-loss-attempt1 \
  --ordinary-retest work/matrix-outcome/retest-f12-p1-dm-loss-attempt2 \
  --ordinary-retest work/matrix-outcome/retest-f15-p2-dm-draw-attempt1 \
  --ordinary-retest work/matrix-outcome/retest-f15-p2-dm-draw-attempt2 \
  --report work/matrix-outcome/audit-final-oilguard.json
```

Both runners support `--resume`; they require the same task set and exact
input/probe hashes, recheck every saved PASS against its log and preserve any
interrupted cell directory before rerunning that cell. The independent audit
checks the exact denominator, unique task keys, JSON/log SHA agreement, the
native evidence chain and each final phase/result/player state. Deliberate
mutations of selected IDs, bank, loser, damage, round restart, post checkpoint
and duplicated markers were all rejected by the host parsers; their local
output is `work/matrix-outcome/parser-negative-checks.txt`.

## OilGuard-kit results

| Outcome | First sweep | Isolated unchanged-input replays | Qualified cells |
| --- | ---: | ---: | ---: |
| Normal win, loss, draw, Time Over | 304/304 PASS | — | 304/304 |
| Death Match win | 76/76 PASS | — | 76/76 |
| Death Match loss | 74/76 PASS | 4/4 PASS | 76/76 |
| Death Match draw | 75/76 PASS | 2/2 PASS | 76/76 |
| Death Match Time Over | 76/76 PASS | — | 76/76 |
| Death Match saw-trap KO | 76/76 PASS | — | 76/76 |
| **Total** | **681/684 PASS** | **6/6 PASS** | **684/684** |

The three first-sweep failures were MVS cells `f02/J1/DM/loss`,
`f12/J1/DM/loss` and `f15/J2/DM/draw`. MAME exited with code 3 and the same
fatal `Attempted to map non-existent port 'IN5'` at startup, before any fighter
selection or combat marker. Their original failed logs and verdicts are
preserved. Two serial one-worker replays per cell, with unchanged ROM, BIOS,
MAME and probe hashes, each reached the expected native result and post phase.
The auditor requires those six separate PASS logs before it counts the three
cells as qualified. It did not reinterpret the failed initial attempts.

All 681 passing first-sweep cases have the expected final phase/result/player
state; none ended in phase 0. The six successful replays also have their
expected final states. The trap cases each log the native saw attack, damage
10, third fall, correct loser and post-result checkpoint. The machine-readable
aggregate is [combat-outcome-oilguard-2026-12-20.json](evidence/combat-outcome-oilguard-2026-12-20.json).
The complete logs and case manifests remain under `work/matrix-outcome/` in
the test workspace.

These historical counts apply to the pinned OilGuard program pair above. The
three startup failures remain visible in that first sweep; the later candidate
tests below use their own immutable inputs and separate logs.

## Jack-helper candidate qualification

The source-built QA_A and QA_B release candidates have byte-identical chip
contents and software-list XML to the tested Jack-helper scratch ROM. Its P1
SHA-1 is `c883ff8a8e0a0e1b09b658ebcc1339e668376731`; P2 SHA-1 is
`d242ef038acb29d8e8612ccccdeb686529bf95e2`. The scratch ZIP SHA-256 is
`db163b2120a96a933d89f435c3906e295c102e2a592f324a0058c2de83743ee5`.
The whole ZIP hashes of the source-built variants differ because of archive
packaging; all 24 decompressed chips and the XML match exactly.

| Evidence on the path to this candidate | Direct result |
| --- | ---: |
| OilGuard Normal, 19 fighters × both sides × AES/MVS × four outcomes | 304/304 PASS |
| Intermediate ending-helper Death Match, same grid | 304/304 PASS |
| Intermediate ending-helper stage-`0x16` saw-trap KO | 76/76 PASS |
| Intermediate ending-helper Normal boss smoke, IDs 17–19, both sides/profiles/four outcomes | 48/48 PASS |
| Jack-helper candidate smoke, IDs 15 and 17–19, both sides/profiles, Normal/DM win and draw | 64/64 PASS |

The intermediate helper used P1 SHA-1
`1f924bc1402e95876c2e563621180eea3f15f7a4` and the same P2 as the
Jack-helper candidate. The auditor rechecked every one of its 304 Death Match,
76 trap and 48 Normal smoke case logs, selected IDs, native result transitions,
log SHA-256 and final states. There were **no** startup failures in these
428 intermediate cases or the 64 direct Jack-helper smoke cases. It also
rechecked the 304-cell OilGuard Normal baseline.

The byte transfer has two explicit steps. From OilGuard to the intermediate
helper, P2 bank 0 is byte-identical. The six changed P2 bytes are at raw
offsets `0x3F9796..0x3F979B` in bank 4. P1 changes are confined to the
end-of-campaign dispatcher and helper (`0x108F8..0x108F9` and
`0x2011C..0x20133` raw offsets). The single-result fixture exits before that
dispatcher; its final phase was checked in every case. The 48 Normal boss
smoke cases independently passed on the intermediate P1.

From the intermediate helper to the Jack-helper candidate, P2 and the other
23 chips are byte-identical. Exactly 13 raw P1 bytes change within
`0x20124..0x20137`, all in the end-of-campaign helper. The new helper adds
`CLR.W $020E(a6)` after the Death Match bank exit to restore the camera/layer
flag at `$10820E`; the branch skips this work in Normal. The sole direct
`JSR $2011E` pattern remains at the ending dispatcher `$108F4`. This code is
reached after the final campaign result, outside the one-result observation
window. All 64 direct Jack-helper smoke cases passed with the expected
post-result states and no phase-0 reset.

The candidate therefore has **608/608 qualified non-trap result cells plus
76/76 saw-trap cells (684/684)** through direct replay and the exact byte
transfer above. The 64-cell smoke is direct evidence on the Jack-helper P1;
the full 684 cells were not all rerun on that last P1. The machine-readable
audits and fingerprints are in
[combat-outcome-final-2026-12-20.json](evidence/combat-outcome-final-2026-12-20.json).
The per-cell logs and manifests remain under `work/matrix-outcome/` in the
test workspace.

## Complementary winner routes on the final candidate

The complementary probes run directly on the Jack-helper candidate with P1
SHA-1 `c883ff8a8e0a0e1b09b658ebcc1339e668376731` and P2 SHA-1
`d242ef038acb29d8e8612ccccdeb686529bf95e2`. For Time Over wins, the
fixture lowers the **opponent's** life to `40` and sets the timer to 1 after
120 consecutive active combat frames. Every Normal round and Death Match
result must show native timer zero, non-KO victim life, the opponent's loser ID
and the expected winner/post-result state. For saw-trap wins, the **opponent**
is moved into the stage-`0x16` saw; the fixture arms that opponent only on the
native `0x0993` trap attack. It requires native damage 10, KO, third fall,
opponent loser ID and the post-result state. Neither probe writes the game's
result or loser flags.

| New route | First full sweep | Isolated unchanged-input replays | Qualified |
| --- | ---: | ---: | ---: |
| Time Over win, Normal and Death Match | 151/152 PASS | 2/2 PASS | 152/152 |
| Stage-`0x16` saw-trap win, Death Match | 76/76 PASS | — | 76/76 |
| **Complement** | **227/228 PASS** | **2/2 PASS** | **228/228** |

The single first-sweep failure was `neogeo-f17-p2-normal-timeout_win`:
MAME exited with code 3 and fatal `Attempted to map non-existent port 'IN5'`
after four emulated seconds, before selection or combat. Its failed log and
verdict remain in the full sweep. Two separate serial replays with identical
ROM, XML, BIOS, MAME and probe fingerprints passed the native Time Over result.
The auditor requires both replays before qualifying this cell. The pilots
preceding the full sweep passed 8/8 Time Over and 8/8 trap cases across AES,
MVS, J1 and J2; the Time Over pilot covered both modes and the trap pilot
included ID 19. Every completed full-sweep gameplay case passed its native
result and post-result oracle on the first attempt.

```sh
python3 tools/mame/test_timeout_win.py \
  --rom work/boss-dispatch/jack_camera_helper --bios-dir work/mame-roms/bios \
  --mame work/mame-0.276/mame --jobs 1 \
  --output work/matrix-outcome/full152-timeout-win
python3 tools/mame/test_trap_win.py \
  --rom work/boss-dispatch/jack_camera_helper --bios-dir work/mame-roms/bios \
  --mame work/mame-0.276/mame --jobs 1 \
  --output work/matrix-outcome/full76-trap-win
python3 tools/mame/audit_complement.py \
  work/matrix-outcome/full152-timeout-win work/matrix-outcome/full76-trap-win \
  --timeout-retest work/matrix-outcome/retest-timeout-win-f17-p2-normal-attempt1 \
  --timeout-retest work/matrix-outcome/retest-timeout-win-f17-p2-normal-attempt2 \
  --report work/matrix-outcome/audit-complement-final.json
```

These commands use fresh output directories; `--resume` validates hashes and
rechecks saved PASS logs if a run is interrupted. The auditor verifies the
exact 152/76 task sets, first-sweep logs, native event order, final states,
fingerprints and both distinct retests. Deliberate mutations of selected ID,
timer-zero evidence, non-KO life, victim, saw attack, damage, loser, final
phase and duplicated result markers were rejected by the host validators
(`work/matrix-outcome/complement-negative-checks.txt`). Its aggregate is
[combat-outcome-complement-2026-12-20.json](evidence/combat-outcome-complement-2026-12-20.json).
Together with the qualified 684-cell baseline, the final candidate has
**912/912 qualified accelerated result-path cells** in this defined scope.

## Limits

These are accelerated life, fall and timer fixtures. They do not prove natural
hit detection or full-life matches, every ordered fighter pairing, CPU AI,
every Death Match trap/stage, long-term multi-match stability, Continue, all
ending/credits routes or physical AES/MVS/NeoSD/MiSTer compatibility. The
post-result checkpoint is limited to the recorded observation window; a
separate campaign bench must observe subsequent fights and endings.
The Time Over draw, every ordered fighter pairing, and all other trap-stage
permutations remain outside the 912-cell denominator.

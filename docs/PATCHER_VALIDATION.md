# Stock-ROM patcher validation history

Download the [complete IPS kit](../patches/WHPR_IPS.zip) and follow the [installation guide](../patches/README.md). Current compact fingerprints are listed below; older fingerprints are recorded in [release restoration](RELEASE_RESTORATION.md). The [startup logo qualification bench](STARTUP_LOGO_VALIDATION.md) pins the compact IPS and NEO hashes and separates MAME from MiSTer rendering evidence.

## Current compact kit

| File | SHA-256 |
|---|---|
| `WHPR_IPS.zip` | `b780f71a8419a084bbd6d7870e7082cbc853a115174c6a66f26c8d440fa5e7a8` |
| `WHPR.neo` | `f00f9c1cf973ffdb5304abac2b4908763909a0b97201b15aa772c07dcf1a8490` |
| `WHPR_NeoSD_C32.neo` | `d9b06588724d0aed6d3e413506c8f61c11972648f4f6cf311eab4d42df6c317b` |
| `WHPR_Patcher.py` | `8b5845e2f6777c14423e4a19a5c573fd0b1fc90a3756f4ac66885cc5bfda62e4` |
| `neogeo.xml` | `21343b5dfcd0c38962cad9dbad487f3736683fd96122e0381469bf13c32c3422` |

### R18 isolated bounded CPU recovery (1 January 2027)

Both stock A/B inputs complete 48/48 patcher checks; all 24 output chips match and both standard and C32 NEO match independently prepared images. The base IPS and C32 relocation overlay are unchanged. Only the bounded CPU recovery delta is included. [R18 qualification](MISTER_FIELD_R18_2027-01-01.md).

### R17 isolated victory dialogue margin (1 January 2027; historical)

The kit now includes only the 96-byte data correction; the C32 overlay and base IPS stage are unchanged. Both stock variants independently generate the exact MAME-tested standard/C32 hashes and pass export verification. [R17 qualification](MISTER_FIELD_R17_2027-01-01.md).

### R16 tools refresh (1 January 2027; historical)

The outer ZIP and patcher have been refreshed, while the two nested IPS
stages, release manifest, MAME XML and NeoSD C32 overlay are byte-identical
to the December 28 release. The new `--check-kit` preflight verifies the
pinned payload without original ROMs and clearly separates integrity from
runtime acceptance. The R16 experimental game code is **not included**.
The two authorized original A/B builds both completed all 48 verified steps
and produced identical 24-component payloads and standard/C32 hashes; 189
focused ROM-free tests passed (173 R16 harness, 8 kit, 3 stock, 5 BackBit).
No new live MAME or physical hardware run was performed for this unchanged
payload. See [field issue tracking](WHPR_INITIAL_BUGS_2027-01-01.md),
[R16 measurements](MISTER_FIELD_R16_2027-01-01.md) and
[numeric evidence](evidence/WHPR_FIELD_R16_2027-01-01.json).

### Geolith Death Match palette guard (28 December 2026)

The December 28 P1 was CRC-32 `aaf8adcf`, SHA-1 `4b7ef98bc66f1cb06d1e885a437a10591691a628`. Only 27 bytes of the earlier December 28 P1 changed; C-ROMs, P2, M1, V-ROMs, S-ROM, the base IPS stage and C32 overlay are unchanged. The native palette animation no longer overwrites active DM colours. 46/46 Geolith palette cases and 8/8 targeted MAME raster cases passed; the exact blue border and non-palette flicker remain open. See [field evidence](GEOLITH_DM_PALETTE_2026-12-28.md).

### Geolith sound, card save and navigation update (28 December 2026)

The new compact P1 is CRC-32 `bd4080e3`, SHA-1
`2346eda2a47244a02acc4ffe07d310564bc7a2ad`; M1 is CRC-32
`13127a54`, SHA-1 `37f674f59958b8cc93f673a4d28958ac3faada46`.
The standard NEO and C32 outputs differ from their exact December 20
predecessors by eight bytes, all program code/navigation data. The P2,
S1, V1–V4 and all sixteen C-ROMs are byte-identical. The base IPS stage
and C32 overlay are preserved unchanged. Both independently supplied A/B
stock archives passed 48/48 component steps and produced identical NEO
fingerprints, MAME software audits and data-level BackBit/Darksoft checks.
The static audit and 421 ROM-free cases passed. [Geolith qualification and limitations](GEOLITH_NAVIGATION_CARD_RELEASE_2026-12-28.md).

### Combined ending and bank-handoff release (20 December 2026)

The frozen candidate has a 2 MiB P1 (CRC-32 `cdd0076b`, SHA-1
`c883ff8a8e0a0e1b09b658ebcc1339e668376731`) and a 6 MiB P2 (CRC-32
`df972c94`, SHA-1 `d242ef038acb29d8e8612ccccdeb686529bf95e2`).
The scratch MAME ZIP is SHA-256
`db163b2120a96a933d89f435c3906e295c102e2a592f324a0058c2de83743ee5`;
its container hash is distinct from the patcher-built A/B ZIPs because of ZIP
metadata. All 24 decompressed chip payloads and the software-list XML agree
across the scratch target and both stock-source outputs. Version A and B
completed 48/48 patcher component steps each; their standard and C32 NEO
exports are byte-identical across sources. The isolated A/B release audits
report static, unit and patcher reconstruction `PASS`, but their own MAME and
hardware fields remain `NOT_RUN`. Separate MAME reports below provide runtime
evidence. The full art-source `rebuild.sh` cannot run in this workspace because
its approved title image and WH2 capture inputs are absent; an independent
source-delta rebuild reproduced every changed P1/P2 byte and all 24 output
chips from both stock inputs.

After installing the matching kit and patcher in `patches/`, the production
release audit passed again for both stock versions: static checks, 413 unit
cases per version, and reconstruction. Sixteen focused static checks across
the two rebuilt outputs and 25 release-pin checks also passed. MAME 0.276
accepted both rebuilt software sets with `romset neogeo:whpdm is good`;
the campaign and C32 runs below provide the separate dynamic evidence.

The final P2 changes six bytes in the stage-`0x17`/`0x18` Death Match
cross-bank raster classifier restore. The fixed P1 uses a length-neutral
26-byte ending helper: after the last Death Match win it returns to bank 0,
clears the stale camera-layer flag and calls the selected native ending.
Normal Game calls that ending directly. Zeus's original preview loop now
returns to the shared credits; this supplies no new Zeus-specific ending art.
The corrected Jack route passed strict AES/MVS 12-win pilots with zero
observed native CPU exceptions and an ordered ending, credits, Game Over and
title return. See the [handoff](DM_ENDING_BANK_HANDOFF_2026-12-20.md),
[campaign](ENDING_CAMPAIGN_MATRIX_2026-12-20.md),
[bank transition](DM_CAMPAIGN_BANK_RESET_2026-12-20.md) and
[boss dispatch](BOSS_DISPATCH_PREFLIGHT_2026-12-20.md) reports. The earlier
22-byte helper's 36/38 Death Match result, with both Jack endings stalled,
remains recorded in the campaign report as the rejected predecessor.

The [result-path matrix](COMBAT_OUTCOME_MATRIX_2026-12-20.md) qualifies
608/608 ordinary win/loss/draw/Time Over cells and 76/76 saw-trap KO cells
over 19 fighters, both controller sides, AES/MVS and applicable modes. These
are accelerated fixtures: 304 Normal cases ran on the earlier OilGuard P1,
304 Death Match and 76 trap cases on the intermediate helper P1, followed by
an exact changed-byte transfer and 64/64 direct final-P1 smoke cases. It is
not a 684-cell direct replay of the final ROM. The full
[ordered pair matrix](PAIRWISE_COMBAT_MATRIX_2026-12-20.md) uses actual native
fighter selection and 180 stable combat frames per ordered pair.

The final same-ROM accelerated solo J1 campaigns passed **38/38 Normal** and
**38/38 Death Match** routes: all 19 fighters on both AES and MVS reached
their ending, credits, Game Over and title return with zero observed native
CPU exceptions. The complete [campaign evidence](evidence/ending-campaign-matrix-2026-12-20.json)
independently rechecks all 76 logs and captured image hashes. The 228
complementary winner routes passed directly on the final ROM, bringing the
accelerated result-path scope to **912/912**. The first MAME Time Over sweep
retains one `IN5` startup failure; two isolated, unchanged-input replays
passed, as recorded in the [result audit](evidence/combat-outcome-complement-2026-12-20.json).
The final QA_A export also passed **38/38 AES solo J2 campaigns** across
Normal and Death Match, with the native ending actor verified as J2 and
ordered credits, Game Over and title return. The [J2 evidence](evidence/ending-campaign-p2-aes-2026-12-20.json)
rechecks every log and PNG. Tested MVS Euro BIOS Start2/Coin1 and Coin2
routes did not establish solo J2; other MVS credit configurations, natural
full-life fights and physical hardware qualification remain open. The
[strict ordered-pair matrix](PAIRWISE_COMBAT_MATRIX_2026-12-20.md) qualifies
**1,444/1,444** native fighter-pair combat entries on the final ROM: every
ordered pair in Normal and Death Match on AES and MVS held 180 stable combat
frames. There were 1,441 first-attempt passes and three pre-selection MAME
`IN5` failures. Seven unchanged-input replays include six passes and one
more `IN5`; each failed key passed twice. This pair-entry scope does not
establish natural full bouts or every arena. The inherited `0x2FFFFE`
bank-register mirror writes remain an open hardware-contract finding;
palette active-access REVIEW events are retained separately in the evidence.

The final C32 export passed 11/11 static relocation checks. Its extended
MAME comparison passed 60/60 AES and 52/52 MVS runs, with 266/266 and
235/235 matching standard-versus-C32 image pairs, the same counts for C32
versus C32 alias, and 15/15 and 13/13 matching placement traces. Neither
profile needed an incomplete-start retry or reported an address outside
the C32 ceiling. Its NeoSD file is 84,283,392 bytes and still declares a
64 MiB C region. Every referenced imported sprite tile is placed below
the 32 MiB address ceiling; the file itself is not a 32 MiB C image.

The final Satellite Beam audio replay passed on AES and MVS from both stock inputs: all 206 sound commands in each run reached the Z80 latch and reply, and all ten `AA` plus ten `A3` effects produced their expected YM2610 key-ons. The A/B 48 kHz WAVs were byte-identical within each BIOS profile and contained mixed audio after the final `AA` event. A representative Hanzou ending replay also passed on both systems with nonzero mixed ending audio and no observed CPU exception. These MAME checks do not qualify physical MiSTer audio or every character ending. See the [audio validation](MISTER_AUDIO_VALIDATION.md).

The 13 strict Jungle pans and four focused stage-`0x17`/`0x19` pans passed
on the preceding 22-byte helper. AES/MVS Continue-versus replays passed on
that predecessor too. The final candidate has the same P2, and its only
further P1 delta is 13 bytes inside the campaign-ending helper, outside
those combat observation windows. These are byte-scope transfers, not direct
final-ROM replays. The strict hardware bench still detects inherited byte
writes to the `0x2FFFFE` bank-register mirror; physical NeoSD/MiSTer/AES/MVS
qualification remains open.

The MVS MODE SELECT printers for LEVEL, CREDIT and their digits use FIX palette 15. The imported palette had set the glyph fill colours to black in palette 0, which also supplies the black edge mask. In MAME 0.276, the pixel changes on MVS are confined to the caption row in solo and versus, before and after Continue. The corresponding AES menu captures are pixel-identical to the preceding kit. [Issue #7](https://github.com/nic034/worldheroesperfectR/issues/7)

### Continue visual checkpoints

The Continue driver captures both PLAYER SELECT and MODE SELECT before and after the return. The standard kit completed the solo and versus routes in MAME 0.276 on AES with UniBIOS 4.0 and MVS with the Europe BIOS. In MVS solo replays on Exploding Spike and Satellite Beam, the simulated 32 MiB C-ROM alias reproduced corruption in MODE SELECT with the standard export. The corresponding PLAYER SELECT captures were pixel-identical with and without the alias, including a separate Exploding Spike run that navigated to Zeus using the controller. With the C32 export, the alias changed none of the captured screens in these solo replays or in the AES and MVS versus replays on Exploding Spike.

The earlier title kit `ca3390d` failed to complete the same solo Continue sequence on Satellite Beam. The client photograph shows a different checkpoint, PLAYER SELECT. Its hardware and kit revision are unknown, and the mosaic shown there was not reproduced in the checked PLAYER SELECT frames. The replays accelerate the defeat and sample specific frames. Physical validation remains open.

### Oil-arena FIX rows and Japanese victory quote

The earlier OilGuard kit puts Death Match life-bar glyphs on FIX palette E, leaving
palette 1 for the original Japanese text renderer. Only the compact P2 bank
shared by the oil arena (`0x15`) and cage (`0x1C`) clears the two native status
print requests after drawing the bar. This prevents the stock status writer
from replacing bar tiles during a move or `ROUND BONUS`. P1, S-ROM, C-ROM and
sound content do not change; the P2 code still occupies 6,138 of its 6,144
available bytes. The NeoSD C32 relocation regions do not overlap the edits.

MAME 0.276 accepted the software set. The 38-scenario Death Match matrix
passed 38/38 on AES with UniBIOS 4.0 and 38/38 on MVS with the Europe BIOS.
The focused arena matrix passed 4/4 per platform for `0x15`, `0x17`, `0x18`
and `0x1C`; a Japanese oil-arena replay recorded zero status writes over the
bar and valid 30-tile upper and lower rows across 1,854 frames. The C32 alias
bench passed 8/8 runs, with 20/20 matching captures on each platform.
The source tests passed 511/511.

Both supported stock WHP variants reconstructed the release through all
48/48 component steps per variant. The 24 decompressed MAME ROM members matched the tested
oil-bank image from either source. Both builds produced the standard and C32
NEO fingerprints recorded in the linked OilGuard report, and their BackBit
and Darksoft exports matched. MAME
reported `romset neogeo:whpdm is good` for both builds. The two generated
`whpdm.zip` archive byte streams differ in their ZIP timestamps; member data
is identical.

The isolated Continue bench passed 52/52 synthetic sensor controls. All four
game routes logged their gameplay `PASS` marker and had no CPU exception,
reset or bank-window mismatch, but the **strict bench verdict is FAIL** on all
four. A pre-existing byte write to the bank register's `0x2FFFFE` mirror at
PC `0x1C0E4` triggers `BANK_BYTE` and `BANK_PORT_ALIAS`; the same events occur
in the preceding candidate. The two versus runs also lack the bench's solo
Continue-screen coverage (`continue_frames: 0 < 1`). Physical NeoSD and
MiSTer qualification remains open. See the [complete visual-fix report](DEATHMATCH_VISUAL_FIX_2026-12-20.md).

### Centered Zeus slot

Two P1 coordinates move the existing Zeus thumbnail and cursor 12 display pixels to the left. With a 320 px viewport the 24 px cell now spans columns 148–171. Four paired Exploding Spike replays reached Zeus through normal controller inputs on AES and MVS, with J1 in solo and J2 in versus, before and after Continue. Every PLAYER SELECT difference was inside the old and new Zeus slot bounds. MODE SELECT and Continue captures matched `b65a959` pixel for pixel in those replays.

The final C32 export also completed the MVS solo replay on Exploding Spike. All seven captured frames matched in the paired run with the 32 MiB address alias enabled.

### MVS floor raster

The MVS credit writer keeps interrupts masked until the shared status-register restore at `$FA12`. This returns through the existing raster checkpoint at `$FA14`, where the VRAM address can be restored. Only the MVS credit writer's return instruction changes in P1. The preceding kit for this comparison is `fab07c6`.

The table gives frames with a floor offset above 8 px across the same eight arena replays on each system in MAME 0.276. The maximum measured MVS offset went from 20 to 17 px. The number of replays within the 8 px limit went from 5 to 6 of 16. The AES counts and maximum offsets matched for every arena.

| Arena | MVS before | MVS after | AES before and after |
|---|---:|---:|---:|
| `0x15` | 21 | 6 | 0 |
| `0x16` | 27 | 2 | 0 |
| `0x17` | 13 | 8 | 1 |
| `0x18` | 49 | 5 | 4 |
| `0x19` | 27 | 5 | 1 |
| `0x1A` | 15 | 0 | 1 |
| `0x1B` | 18 | 1 | 0 |
| `0x1C` | 0 | 0 | 0 |
| **Total** | **170** | **27** | **7** |

All 16 runs had zero writes outside the floor table and zero VRAM resume-address errors. MVS `0x16` still failed its separate variable-decor assertion. Two 1,500-frame MVS movement-and-jump replays, on Exploding Spike and Skinhead, also reported zero table or VRAM resume-address errors.

On MVS, Captain Kidd's Shark Knuckle still recorded 27 missed game updates on Exploding Spike and 79 on Jungle, each over 718 measured frames. MiSTer audio remains open. [FPGA capture procedure](MISTER_AUDIO_VALIDATION.md)

#### Follow-up on the centered Zeus kit (`328c356`)

All eight arena replays on AES and MVS reproduced the floor-offset counts above. The worst offsets were 15 px on AES and 17 px on MVS. Both `0x1C` replays completed with zero measured floor offset over 1,021 measured frames each. Neither profile recorded writes outside the floor table or VRAM resume-address errors.

The MVS `0x16` decor alerts were two SCB4 writes from `$2F83D4` to foreground relay slot 300, at lines 26 and 25. The two-column chain measured 17 px wide. The writes moved its X from 436 to 438 and from 445 to 449. Both positions of the entire chain were outside the visible horizontal area. The observer records these events as `D_OFFSCREEN`. The floor observer still records two frames above 8 px, with a maximum of 13 px.

Six Captain Kidd move replays in MVS NORMAL recorded zero missed updates each. The same routes on Jungle (`0x18`) recorded the following misses per 718 measured frames.

| Move | Jungle missed updates |
|---|---:|
| Pirate Ship Blast | 23 |
| Shark Knuckle | 79 |
| Spiral Kick | 6 |
| Shark Upper | 103 |
| Hyper Dash Kick | 5 |
| Aerial Shark Kick | 3 |

### Zeus and NEO-DIO versus damage

One controller input per replay against an idle Ryofu at close range. Three standing inputs were tested for all 19 fighters on both sides in MVS NORMAL, and one special input was tested for nine fighters. The matched replays preceding the adjustment used `1485b1c`. With Ryofu at full life, the 17 comparison fighters dealt 6–20 for A, 19–41 for A+B and 22–46 for C+D. The seven comparison specials dealt 9–38.

| Attack | NORMAL before → after | Death Match `0x1C` before → after |
|---|---:|---:|
| Zeus standing A | 30 → 23 | — |
| Zeus standing A+B | 44 → 38 | — |
| Zeus standing C+D | 64 → 49 | 39 → 31 |
| Zeus Megaton Punch | 114 → 76 | 68 → 48 |
| NEO-DIO standing A | 11 → 11 | — |
| NEO-DIO standing A+B | 19 → 19 | — |
| NEO-DIO standing C+D | 39 → 35 | 24 → 22 |
| NEO-DIO Ground Saver | 54 → 46 | 34 → 29 |

Each pair matched on J1 and J2, including hit frames, attack IDs and hit count. AES NORMAL reproduced the four post-adjustment C+D and special totals on both sides. Dragon's control inputs matched before and after. With Ryofu holding down-back in MVS NORMAL, the two specials still dealt two points per guarded impact. The change replaces 11 damage values in each combat bank. The game uses those values for both human and CPU fighters. The tests cover the inputs shown and one Death Match arena.

## Title-screen fix

The compact kit spaces the title routine's VRAM reads and writes and updates sprite tile pairs only as the highlight advances. Four C-ROM tiles restore the rays on the right of the R. The fix is included in the standard build and the NeoSD C32 export.

The timing build restored the title on NeoSD with firmware `1.06 R10 40`. The flare comparison in MAME 0.276 covered 256 matched AES frames. All pixel changes were confined to the flare. The current standard and C32 exports include both title fixes.

## Combat performance

The Death Match floor loop accumulates twice the camera step and masks off its fractional bits. The optimized loop produced the same position words for all 65,536 camera steps across all 79 computed lines. The TRAP #15 table retains its first entry and all target mappings and searches common combat calls earlier. The raster handler skips a floor write once the table is exhausted and can update the floor while the sprite sorter is working in RAM. The five compact Death Match banks use the same floor calculation and dispatch order.

| File | SHA-256 |
|---|---|
| `WHPR_IPS.zip` | `c1589fd1a5bd5919c093c28b4960324e9df19be2344a591caf495265f613bea8` |
| `WHPR.neo` | `b23cb48899a6366735cb3e9d5e71d8633eb46c5e0f912d675bee91ef95a7d039` |
| `WHPR_NeoSD_C32.neo` | `42973f8aeeda3902a8f3ff13eca9032636801e4eae5af11b79c6bd468edb1464` |

### Measure combat cadence

Run the probe with the patched MAME set, matching `neogeo.xml` and Neo Geo BIOS archives.

```sh
python tools/mame/test_combat_performance.py --rom OUT --bios-dir bios --output performance --jobs 4
```

The defaults cover 24 special-move routes across all 19 fighters on MVS, in NORMAL and on Exploding Spike (`0x17`) in Death Match. The fixture selects the fighters and arena. It then uses controller inputs and requires the expected move to enter a special state. Aerial Shark Kick uses its command-move state and attack ID. Use `--profile aes:unibios40` for AES, `--side 2` for the other controller, `--stage 19` for another Death Match arena or `--mirror` for two fighters executing the same move. `--max-missed 0` makes the probe fail when a replay misses any update.

`cadence.csv` records the game's update marker, video IRQ acknowledgements and both hitstop timers separately for each active video frame. `results.json` reports the number of frames with zero updates, the observed special states and update timing in emulated 68000 cycles. The video timing in MAME at its nominal clock is about 59.186 Hz. A missed update means a video frame elapsed without the game's frame-service marker. The reported average is the rate of game updates. [Neo Geo display timing](https://wiki.neogeodev.org/index.php/Display_timing)

| MVS special-move route | Misses on arena `0x17` | Misses on arena `0x19` |
|---|---:|---:|
| Kidd, Pirate Ship Blast | 3 → 2 | 6 → 3 |
| Kidd, Shark Knuckle | 38 → 27 | 33 → 27 |
| Zeus, Megaton Punch | 10 → 4 | 11 → 5 |
| Son Gokuu, Rising Kick | 62 → 35 | 26 → 9 |

Each pair uses 718 measured frames in MAME 0.276 with the Europe BIOS. The input sequence was held constant across both revisions. On AES with UniBIOS 4.0, Pirate Ship Blast went from 5 missed updates to 3 and Shark Knuckle from 65 to 59 on `0x17`. The heaviest scenes can still miss updates. Hardware cadence and video timing on the MiSTer core and physical Neo Geo remain open.

The 48-route MVS comparison exercised a special move on all 19 fighters, including six Kidd moves. The 12,912 active Death Match frames per build went from 126 missed updates to 67 on Exploding Spike, with no route recording more misses. The 12,912 NORMAL frames per build showed zero missed updates. Both stock inputs generated matching contents in all six export files. MAME accepted both patched software sets. The version B startup replays passed the title, bank and mode transitions on AES and MVS.

The eight arenas were replayed on both systems. The floor observer recorded zero writes sourced outside the table and zero VRAM address errors on resume in all 16 runs. Five runs passed the 8 px floor assertion, compared with one on the Continue kit. Other runs still showed brief floor offsets, with a measured maximum of 20 px. The standard AES and MVS exports and the C32 export returned to the next fight after a loss and Continue on Satellite Beam under MAME.

### Turbo feasibility

The MVS bench measured pairs of 718 video frames with Kidd's Shark Knuckle and Zeus's Megaton Punch. The temporary probe changed the value returned by the VBlank counter read at `$EACA` once per eight native frame services, only while the normal comparison would wait. Both NORMAL replays executed 89 such bypasses and still recorded 718 frame services. The number of video IRQ acknowledgements and the frame period of 202,752 emulated 68000 cycles matched the control runs.

| Death Match replay | Services at standard timing | Services with the experimental wait bypass |
|---|---:|---:|
| Kidd, `0x17` | 691 | 697 |
| Kidd, `0x18` | 639 | 644 |
| Zeus, `0x17` | 714 | 716 |
| Zeus, `0x18` | 710 | 708 |

The Jungle Zeus run lost two services and the Exploding Spike Zeus run contained two frames with a double service. These runs do not establish a consistent higher combat cadence. The wait bypass is a MAME diagnostic and is absent from the patch kit.

A separate probe added one eighth of Hanzou's forward walking velocity to the horizontal write at `$9C58`. Over the same 28 movement updates, the distance increased from 38 to 43.25 px in NORMAL and from 42 to 47.25 px on Death Match `0x1C`. J1 and J2 matched. The test covers open-space movement. A playable option still needs both directions, corner and guard contacts, dash states, throws, and the water-stage glide path tested with the same input and collision rules.

The cadence runner exposes `--turbo-movement` for the earlier walking-only experiment. Four 718-frame Hanzou replays reached Dragon Wave and exercised the modified walks on AES and MVS. Both profiles recorded 45 forward and 24 backward modified steps in NORMAL and 40 forward and 43 backward on Jungle.

#### Standard and Turbo in the IPS kit

After the fighters have been confirmed, PLAYER SELECT shows **STANDARD** above **TURBO**, beneath the portrait grid. Up selects Standard, Down selects Turbo, and a fresh A press confirms before MODE SELECT opens. The prompt starts on Standard and defaults to it after 600 video frames. Player 1 controls the shared choice in versus. A solo player uses their own controller.

Turbo adds one eighth of the signed horizontal displacement to forward and backward walks and dashes. The change applies to the two fighter objects in active combat. The water arena keeps its native glide. The animation interpreter uses the same instruction cycle budget in Standard as the native call path. The default game clock, attack and recovery timing, and trap physics stay native. [Selector](../src/asm/turbo_preview.s) · [Movement](../src/asm/turbo_move.s)

MAME 0.276 passed 32 Hanzou replays across all eight Death Match arenas on AES and MVS in both speeds. The observer verified that every write to the two prompt rows occurred during vertical blank, all 20 overwritten FIX cells were restored, and the following VRAM write used the correct address. Combat recorded zero invalid VRAM resumes, out-of-table floor writes or double game updates. The largest floor offset was 4 px in these 358-frame combat samples. In the 540-frame versus dash replay on Jungle, both systems recorded 102 accelerated P2 steps after P1 chose Turbo. A separate timeout replay on both systems confirmed Standard.

On AES and MVS, joining as P2 during the solo speed prompt returned to fighter selection and opened a new prompt controlled by P1. Four solo and versus Continue replays chose Turbo before the first fight and Standard on the return. The round clock revealed `199` and reached `198` in all ten observed round intros. On MVS, all 20 paired Jungle checkpoints matched between the C32 export with and without the simulated 32 MiB alias.

In four 718-frame Jungle replays of `18445a8`, Standard matched a control with the same speed prompt and the original movement call. Shark Upper missed 50 and 47 updates on AES and MVS respectively, and Shark Knuckle missed 87 and 78. The earlier Jungle kit without the prompt missed 65 and 60 on Shark Knuckle. The prompt changes when the fight begins, and the newer replays included an additional blocked hit on each system. On AES, the long pan on `0x15`, `0x16` and `0x19` matched the prompt-only control, including three foreground writes flagged by the decor observer on `0x16`. [Current Jungle measurements](#jungle-interrupt-timing)

For developer replays, use `python3 tools/build/turbo_preview.py OUT work/turbo-validation` with the 68000 binutils on PATH to generate the symbol file for the existing runtime observer. With `test_combat_performance.py`, use `--rom work/turbo-validation --case hanzou --native-turbo normal`, `p1`, `p2` or `timeout`. The P2 replay holds P1's fighter confirmation across entry, attempts Down and A on P2, then confirms Turbo on P1. Use `--native-turbo-dashes` to measure a forward and retreat dash as well.

#### Jump-direction input fix

The fixed P1 direction decoder at `$2D2A8` indexes a 512-byte native delay table at `$2CD38` (32 fighter indices × 16 direction combinations). Both verified stock P1 dumps contain only zero bytes in that table. The Turbo selector and floor-resume code reused the range; 421 entries in the preceding compact release `6c62ae1` contained nonzero instruction/data bytes. The native decoder interpreted these bytes as a delay at player RAM `$6040(a5)` and could suppress movement even when the controller correctly sampled a diagonal. The defect affects **both** Standard and Turbo, since both load the same P1.

The fix changes a single P1 byte at CPU address `$2D2AF`: the instruction `move.b (a1,d0.w),(a0)` (`10b10000`) becomes `move.b #0,(a0)` (`10bc0000`). This is the original lookup result for every one of the 512 entries. The instruction size, register usage and MOVE condition-code semantics are preserved; the previous LEA and both injected code regions are untouched. No jump velocity, acceleration, animation, walk/dash scaling, P2, sound, graphics, or C32 overlay is changed. The builder guards the opcode in [jump_direction.py](../tools/build/jump_direction.py) and applies the same fix if the speed selector is rebuilt.

In MAME 0.276, Dragon on P1 in MVS NORMAL received a six-frame forward+up input, but the preceding release remained in walk state with a nonzero countdown and never launched. The candidate received the same control and launched in both speeds. Up, backward+up and forward+up all produced the expected horizontal movement (or no movement for straight up), with the delay remaining zero.

With Dragon on P1 facing right (MVS NORMAL), four transition inputs per speed were repeated on `6c62ae1` and the corrected P1: horizontal-first (one frame) diagonals and an eight-frame walk followed by a diagonal, both forward and backward. All eight old attempts failed to launch despite controller and game-latched input coverage. All eight corrected attempts launched in the commanded direction. The maximum contaminated delay was 79 ticks backward and 38 ticks forward. The corrected decoder's actual writes at `$2D2AE` were all zero. In 22 corrected transition trials (11 per speed), pressing Up first for one frame elected the vertical jump, as expected from the native input ordering; forward dash into a diagonal launched in both speeds, whereas backward dash at native state 13 did not. No new buffering or dash-cancel rule was installed.

[Per-trial measured results (CSV)](WHPR_JUMP_DIRECTION_2026-12-16.csv). The clean MAME matrix completed 16/16 NORMAL fights (AES UniBIOS 4.0 and MVS Europe, P1/P2, both facings through real fighting inputs and both speeds). All 48 direct jumps travelled in the commanded direction. All 96 observed initialization writes to the native delay were zero. Two additional MVS Death Match `0x17` fights completed ten direct and horizontal-first jumps in both speeds (24 delay writes, all zero). Hanzou Dragon Wave and Kidd Shark Knuckle in four AES/MVS NORMAL replays reached their expected special states, each with zero missed updates over 358 measured frames. A roster sweep with P1 in MVS NORMAL additionally exercised every one of the 19 fighters: 95/95 direct and horizontal-first jumps in Standard and 57/57 direct jumps in Turbo. In total the corrected P1 passed 232 controller checks across 58 fights, including 230 actual jumps and two preserved backward-dash lockout observations. All 500 observed native direction-delay initialization writes were zero.

Reproduce the NORMAL matrix with the rebuilt kit and both BIOS archives:

```sh
python tools/mame/test_jump_direction.py --rom OUT --bios-dir bios --output jump-results --profile aes:unibios40 --profile neogeo:euro --fighter 1 --repeats 1 --frames 1100 --jobs 4
```

The fixture selects fighters and arena and uses active controller ports for steering, crossover and jumping; it never writes fighter coordinates, state, jump velocity, input history or the speed setting. `jumps.csv` and `delay-events.csv` log the received input, relative trajectory and actual native delay writes. `results.json` separates missing fixture coverage from observed trajectories. For transition tests, select `--side 1 --facing right --pattern direct --pattern horizontal-first --pattern up-first --pattern walk --pattern dash --frames 2000`. See the [analyzer tests](../tools/mame/test_jump_direction_results.py).

The kit regenerated identical outputs from the two validated stock ROM archives. All 24 components, the ordinary and C32 NEO fingerprints, the BackBit and Darksoft exports, and both MAME software audits passed. The previous kit is still accepted by the standalone patcher. The paired floor handlers and all other ROM regions remain byte-identical. However, the MVS Turbo Jungle controller-driven pan now takes a different trajectory: one frame reached a 10 px floor offset (the prior run peaked at 8 px), with no foreground, out-of-table, VRAM-resume or reserved-palette error. In the corresponding stage `0x1A` pan, both revisions peaked at 5 px and passed those checks. This remains a separate floor-timing qualification item, not an assertion of pixel-identical rendering. Physical AES/MVS, NeoSD and MiSTer response remains to be confirmed.


#### Experimental Turbo recovery

Add `--fast-recovery` to the same build command. This shortens one verified non-attacking recovery pose by two game ticks for each of Dragon Wave (Hanzou), Shark Knuckle and Shark Upper (Captain Kidd). The hook checks the Turbo choice, active battle state, player object, script pointer, original duration and phase flags. Other duration stores follow the original path. It leaves the global clock and the damage tables alone.

All 32 Standard and Turbo replays passed in Normal Game and Jungle on AES and MVS. Standard shortened zero recoveries. Turbo exercised all three shortened poses and zero for the Zeus control. Against the walking-only Turbo preview, the Normal Game replays produced the same damage and measured hitstop. On Jungle, Hanzou's later one-point Dragon Wave guard contact was replaced by a ten-point flame hit on both BIOS profiles. The Jungle Zeus control also missed one more game update per profile with the added hook. Keep the recovery changes opt-in while expanding collision, combo and trap coverage and reducing the hook's cost.

### Eight-arena Death Match comparison (12 December 2026)

[Per-arena results (CSV)](WHPR_DEATH_MATCH_2026-12-12.csv). This reproduction compares the Continue-fixed kit `2084605` (avant) with the cadence kit `2ed9762` (actuel), using MAME 0.276 on AES with UniBIOS 4.0 and MVS with the Europe BIOS. The two stock inputs rebuilt matching export contents, and `-verifysoftware neogeo` accepted both rebuilt sets.

- **Cadence:** Shark Knuckle, player 1, same test inputs, 718 measured frames per arena and profile. Missed game updates fell from 786 to 635 across 11,488 frames; none of the 16 paired runs regressed. Jungle (`0x18`) remained the heaviest, with 80 misses on AES and 79 on MVS. These are game-update counts, not display FPS.
- **Floor raster:** the 8 px assertion passed in 5/16 runs, versus 1/16 before. Jungle and Exploding Spike (`0x17`) both reached 20 px in MVS, despite fewer affected frames than before. Every sampled offset above 8 px in the current runs coincided with a skipped floor write. No writes from outside the floor table or VRAM resume-address mismatches were observed. One decor replay is not a bound for all gameplay paths.
- **Coverage limit:** the separate hardware-contract run stopped at its MVS synthetic sensor controls. It does not provide a new gameplay qualification result. [MiSTer audio](MISTER_AUDIO_VALIDATION.md) still requires a capture from the FPGA core.

To reproduce the coverage, run `tools/mame/test_modes.py --compact-banks --background` for both BIOS profiles. For cadence, use `tools/mame/test_combat_performance.py --case kidd-knuckle --profile aes:unibios40 --profile neogeo:euro --mode dm --frames 720` and pass each arena ID `15` through `1c` using repeated `--stage` flags, with the rebuilt kit and BIOS paths.

### Jungle raster isolation

MAME 0.276, release kit `328c356`, Kidd's Shark Upper against a guarding Ryofu. Each replay measured 718 video frames and acknowledgements remained present for all VBlanks.

| Profile | Exploding Spike | Jungle | Jungle bypassing floor writes during sprite VRAM access | Jungle bypassing all floor IRQ work |
|---|---:|---:|---:|---:|
| AES, UniBIOS 4.0 | 7 missed updates | 107 | 22 | 1 |
| MVS, Europe BIOS | 7 missed updates | 103 | 28 | 1 |

In both diagnostics the harness verified the handler signature `33FC0002` at `$10EA80`. The targeted bypass redirected the branch at `$10EA9C` from `$10EAF6` to `$10EAF0` (`6658` → `6652`). That change skipped the floor write and advanced the table cursor whenever the handler interrupted sprite VRAM access. The full bypass replaced the saved-register opcode `48E7` at `$10EA88` with `RTE` after the IRQ2 acknowledgement. IRQ2 acknowledgements and three flame-trap contacts remained observable on each Jungle replay. Both bypasses altered per-line floor rendering and could change contact timing. The shipping kit retains the floor handler.

In the original Jungle runs, the VBlank interrupted the native wait at `$EACA` or `$EACE` on 209 of 210 missed-update frames. The targeted bypass attributes most of the cadence effect under this load to handling the interrupt during sprite VRAM access. This gives a target for optimization that preserves both the floor write and the interrupted VRAM address. The cadence runner reports `misses_in_vblank_wait`. Use `--case kidd-upper --mode dm --stage 17 --stage 18 --frames 720` with both BIOS profiles for the stock timing comparison.

Two experimental selector-4 programs retained the floor write, VRAM address restoration and skip conditions. The first used one table byte per interrupted instruction in the normal and compressed SCB1 routines. It calculated the resume address from the saved `D0`, avoiding the general decoder call and its `D1` save. The second also routed the common SCB1 range directly to that decoder before taking the existing SCB3 path.

| Profile and arena | Release | Direct SCB1 table | Direct table and early SCB1 dispatch |
|---|---:|---:|---:|
| AES, Exploding Spike | 7 | 3 | 7 |
| AES, Jungle | 107 | 83 | 106 |
| MVS, Exploding Spike | 7 | 6 | 12 |
| MVS, Jungle | 103 | 104 | 121 |

Values count missed updates over 718 video frames with the same controller replay. On the separate Jungle decor replay, the direct-table build had zero VRAM resume-address errors, but MVS frames with a floor offset over 8 px increased from 5 to 9. Neither variant consistently improved both profiles. Both remain outside the release.

Add `--raster` to the cadence command to measure floor offsets and check VRAM resumes during the very same fight. Compare builds with the same observer settings. The run writes `cadence.csv`, the raster counters, and separate floor and resume-address error traces. It rejects missing raster coverage, wrong VRAM resumes and floor writes sourced outside the table. The report retains the peak offset and count of affected video frames separately from the missed-update count.

A separate prototype reordered the busy-PC range comparisons in the RAM IRQ handler. Its only ROM change was in selector 4. With the raster observer active, Jungle went from 122 to 123 missed updates on AES and from 103 to 106 on MVS. Skipped floor writes increased from 474 to 700 on AES and from 466 to 581 on MVS. The prototype was discarded.

A column-renderer prototype used the carry from each mask rotation to branch instead of testing the top bit separately. It retained the same VRAM write sites and the new instruction boundaries were covered by the existing raster ranges. On BIOS-verified MAME runs with Shark Upper, Jungle went from 107 to 101 missed updates on AES and from 103 to 102 on MVS. Skipped floor writes went from 420 to 399 on AES and from 466 to 488 on MVS, with zero wrong VRAM resumes. On MVS with Shark Knuckle the missed updates went from 79 to 80, and with Megaton Punch from eight to seven. This candidate remains outside the published kit.

The follow-up moves each mask rotation to the loop entry and advances `DBRA` by one instruction. It updates the interrupted-PC resume maps in all five Death Match banks for the new loop exits. Build this candidate separately with `python3 tools/build/column_preview.py OUT work/column-preview`. Add `--neo` to verify the matching NEO layout. The builder checks the original P1 and P2 identities and verifies the resulting archive against its MAME manifest.

| Jungle replay | AES missed updates | MVS missed updates |
| --- | ---: | ---: |
| Shark Upper | 107 → 94 | 103 → 96 |
| Shark Knuckle | 80 → 79 | 79 → 77 |

The four comparisons captured 718–719 video frames per run. Skipped floor writes fell in all four comparisons. The candidate recorded no invalid VRAM resume and no floor offset over 8 pixels on those Jungle runs. A separate Shark Knuckle replay on each of the eight Death Match arenas and both BIOS profiles recorded zero invalid resumes and zero out-of-table floor writes. Arena `0x16` still exceeded the 8 px floor threshold, reaching 12 px on MVS and 13 px on AES. Run `test_combat_performance.py --case kidd-knuckle --raster --mode dm --frames 720` with `--stage 15` through `--stage 1c` and both profiles to reproduce the sweep. Physical capture and broader sprite and floor coverage remain open. The patch kit uses the qualified renderer.

A separate decor replay compared the portable overlay against the published kit with the same BIOS and inputs. Jungle still exceeded 8 px on both systems. On AES, frames above that threshold decreased from four to one while the maximum increased from 10 to 12 px. On MVS, those frames decreased from five to two and the maximum fell from 13 to 10 px. The same renderer also regressed arena `0x16`. AES rose from zero to two frames over 8 px and MVS rose from two to six. No out-of-table writes or incorrect VRAM resumes were observed in the four comparisons. The overlay stays optional because the renderer affects all arenas.

### Jungle cadence in the standard kit

The floor interrupt consumes two rows per call on Jungle (`0x18`). The safe write uses the rounded midpoint of the two X coordinates. When an interrupt reaches the sprite uploader, the handler uses the existing checked write and restores the VRAM address where required. The installer reloads the standard RAM handler at stage initialization. It enables the paired rows only for Jungle, including when Exploding Spike (`0x17`) loads through the same program bank. [68000 source](../src/asm/jungle_raster.s)

MAME 0.276 ran each controller replay for 718 measured frames with the same input timings on the clock and audio kit (`0cc8936`) and the Jungle kit.

| Replay on Jungle | AES missed game updates | MVS missed game updates |
| --- | ---: | ---: |
| Kidd Shark Upper | 107 → 50 | 103 → 48 |
| Kidd Shark Knuckle | 80 → 65 | 80 → 60 |
| Kidd Pirate Ship Blast | 23 → 8 | 23 → 9 |
| Kidd Aerial Shark Kick | 3 → 1 | 3 → 1 |
| Kidd Hyper Dash Kick | 5 → 1 | 5 → 1 |
| Kidd Spiral Kick | 6 → 3 | 6 → 2 |
| Zeus Megaton Punch | 9 → 5 | 8 → 5 |

The fourteen replays had zero double updates, invalid VRAM resumes or writes outside the floor table. The highest combat floor offset in the new kit was 8 px. The scripted pan and jump replay covered 1,021 Jungle frames on each profile. Frames over 8 px fell from four to zero on AES and five to three on MVS. Peak offsets fell from 10 to 5 px on AES and 13 to 10 px on MVS. The remaining MVS offsets occur during the pan.

The other seven arenas retained their floor and VRAM results on both profiles. All 42 visual checkpoints on those arenas matched pixel for pixel. The MVS C32 comparison on Jungle passed 20 paired image checkpoints with and without the simulated 32 MiB address alias. Both original WHP inputs rebuilt identical output contents.

Four solo and versus Continue replays moved from Jungle to Exploding Spike on AES and MVS. They observed the Jungle reload value `$0301` during the first fight and the standard `$0180` reload and original IRQ handler after Continue. The clock reveal and subsequent step to `198` passed on all ten observed round intros.

Compare cadence with `tools/mame/test_combat_performance.py --mode dm --stage 18 --raster --case kidd-upper --case kidd-knuckle --frames 720 --profile aes:unibios40 --profile neogeo:euro`. Run the eight-arena comparison with `tools/mame/test_modes.py --compact-banks --background` on each BIOS and both kit revisions. The raster observer measures both rows of each Jungle pair. It reports the existing displacement threshold independently of VRAM integrity. Timing on physical MiSTer, AES and MVS remains to be measured.

### Jungle cadence phase trace (19 December 2026)

The optional `--phase-trace` switch records the native update marker, video
and raster IRQ acknowledgements and the first recognized floor VRAM data
write after each qualified raster acknowledgement. It observes but never
replaces a bus value or writes game memory. The Python validator reconciles
every event against the original per-frame counters and checks event ordering,
the update offset, IRQ identity and the interrupted VBlank PC. Unmatched IRQs
remain visible; the trace does not assume every IRQ writes the floor.

MAME 0.276, on the unchanged published ROM reconstructed from stock A
(`whpdm.zip` SHA-256 `f388891f7ee52b471797a89215bf743a0cc5f6894171b3a83382938d67374a7f`),
recorded six 358-frame Shark Upper replays. All six cadence CSVs are byte
identical to their primary references from the previous 30-scenario bench;
the strict comparator passed all six. An independent older MVS Jungle repeat
differs in one update offset (60 cycles), with identical frame/IRQ counts.
This is not evidence that all emulator replays are bit-deterministic.

| Shark Upper (358 frames) | AES missed | MVS missed | Median partial IRQ cycles in updated frames | Median partial IRQ cycles in missed frames (AES / MVS) |
| --- | ---: | ---: | ---: | ---: |
| Normal | 0 | 0 | 0 | n/a |
| Death Match 0x16 | 9 | 7 | 8,750 | 14,850 / 14,238 |
| Jungle 0x18 | 20 | 20 | 8,750 | 12,775 / 12,738 |

Eight additional 718-frame replays enabled both `--phase-trace` and
`--raster`, testing Shark Upper and Shark Knuckle on Exploding Spike and
Jungle with AES UniBIOS 4.0 and MVS Europe. All 5,744 measured frames had
zero double updates and zero missing video IRQ acknowledgements. All
eight runs passed the floor/VRAM checks (maximum 4 px, zero frames above
8 px, zero writes outside the floor table, zero invalid VRAM resumes).
The long Shark Upper Jungle test again recorded 20 misses per profile,
17 with both fighters at state `0xc8` and three with Kidd at `0x104`.
Shark Knuckle differed: the missed frames mainly had Kidd at `0x0a`.
The two observers together captured 439,570 events; the six short tests
captured 75,646.

On Jungle's missed Shark Upper frames, the interrupted PC `0xc3f4`
had 19 (AES) / 23 (MVS) matched floor writes, with a median interval
of 728 cycles from ACK to write versus 350 cycles for `0xeace`.
`0xbc78` and `0xbba2` also recur. This narrows the next investigation
to the sprite-upload/IRQ interaction rather than the special-move
routine alone. It does **not** establish CPU occupancy or causal
responsibility: ACK-to-write timing excludes the IRQ entry and tail,
may include nested activity, and omits skipped writes. A cross-frame
interval is charged to the frame containing its write, while the
per-PC missed-frame table groups by the acknowledgement frame.

To reproduce:

```sh
python3 tools/mame/test_combat_performance.py --mame mame \
  --rom OUT --bios-dir bios --output work/phase-trace \
  --profile aes:unibios40 --profile neogeo:euro \
  --mode normal --mode dm --stage 16 --stage 18 \
  --case kidd-upper --frames 360 --phase-trace
python3 tools/mame/test_combat_performance.py --mame mame \
  --rom OUT --bios-dir bios --output work/phase-raster \
  --profile aes:unibios40 --profile neogeo:euro \
  --mode dm --stage 17 --stage 18 --case kidd-upper \
  --case kidd-knuckle --frames 720 --phase-trace --raster
```

[Short replay evidence](evidence/jungle-cadence-phases-2026-12-19.json) ·
[Long replay evidence](evidence/jungle-cadence-raster-phases-2026-12-19.json).
This change is restricted to testing and documentation: no production
game code, IPS kit, memory allocations, graphics or roster entries
changed. The extension character is still disabled. Physical AES/MVS,
MiSTer, broader input coverage and an actual cadence fix remain open.

### Jungle interrupt timing

One unsigned bound check sends PCs outside `$BC12–$C0AB` straight to the original slow writer. The remaining comparisons use 16-bit offsets and select the same address restore for each supported sprite upload instruction. The handler retains the paired floor rows and the `$0301` timer reload. [68000 source](../src/asm/jungle_raster.s)

These Standard replays compare the preceding Standard and Turbo kit `18445a8` with the revised interrupt handler in MAME 0.276. Each row measures 718 video frames on each profile.

| Jungle replay | AES missed game updates | MVS missed game updates |
| --- | ---: | ---: |
| Kidd Shark Upper | 50 → 22 | 47 → 22 |
| Kidd Shark Knuckle | 87 → 5 | 78 → 5 |
| Kidd Pirate Ship Blast | 1 → 1 | 1 → 1 |
| Kidd Spiral Kick | 3 → 1 | 3 → 1 |
| Kidd Hyper Dash Kick | 2 → 0 | 2 → 0 |
| Kidd Aerial Shark Kick | 1 → 0 | 1 → 0 |
| Zeus Megaton Punch | 3 → 1 | 2 → 1 |

All 32 Hanzou replays across the eight arenas passed VRAM and floor coverage checks. The other seven arenas matched all 112 paired image checkpoints across the two speeds and BIOS profiles. The four 1,021-frame Jungle pans stayed within 8 px and recorded zero invalid VRAM resumes. On MVS, the counts above 8 px fell from two to zero in Standard and from one to zero in Turbo. The MVS C32 replay on Jungle again matched all 20 checkpoints with the simulated 32 MiB alias enabled. NTSC emulation supplies these measurements. Physical AES, MVS and MiSTer results remain open.

Use `tools/mame/test_modes.py --compact-banks --case decor_18` with the rebuilt kit and BIOS paths. Add `--background-speed turbo` to run the same pan after a verified Turbo selection.

### Saw arena floor and foreground

The Saw arena reuses the paired floor interrupt with the `$0301` timer reload. The stage-specific handler preserves the VRAM address when it interrupts a compressed sprite column or a supported sprite control upload. The foreground copy runs only while the video counter leaves enough blanking time to complete it. [68000 source](../src/asm/saw_raster.s)

MAME 0.276 measured the same 1,021-frame pan in the preceding kit `66d258b` and the Saw kit `828b8c3`.

| Profile and speed | Peak floor offset before | Peak floor offset after |
| --- | ---: | ---: |
| AES Standard | 13 px | 5 px |
| AES Turbo | 25 px | 8 px |
| MVS Standard | 10 px | 5 px |
| MVS Turbo | 8 px | 7 px |

Across all 12 pans, including starts at frames 2280 and 2360, the revised kit recorded zero frames over 8 px, invalid VRAM resumes, out-of-table floor writes or late visible foreground changes. It also recorded zero sprite attributes using the palette slots that hold the Saw arena resume code. The AES and MVS C32 comparisons each matched 20 image checkpoints with and without the simulated alias.

The eight 899-frame Shark Upper and Shark Knuckle samples still include larger offsets during combat. Frames over 8 px fell from 146 to 25 in aggregate. The P2 Shark Knuckle replay on MVS recorded a peak of 20 px, compared with 15 px in that route on the previous kit. That peak followed missed floor writes during native sprite control and column uploads. These peaks and testing on physical AES, MVS and MiSTer remain open.

The collision replay exercised the saw on both profiles. Four solo and versus Continue replays passed along with their clock-reveal checks. Both stock WHP inputs rebuilt the same chip contents and passed the MAME software-list audit.

The other seven arenas matched the preceding kit in all 28 paired pans and all 84 image checkpoints. These are the maximum measured floor offsets in pixels for both kits.

| Arena | AES Standard | AES Turbo | MVS Standard | MVS Turbo |
| --- | ---: | ---: | ---: | ---: |
| `0x15` | 12 | 14 | 8 | 8 |
| `0x17` | 6 | 14 | 8 | 7 |
| `0x18` | 5 | 7 | 5 | 8 |
| `0x19` | 12 | 13 | 8 | 12 |
| `0x1A` | 10 | 12 | 11 | 7 |
| `0x1B` | 8 | 12 | 10 | 10 |
| `0x1C` | 0 | 0 | 0 | 0 |

Both kits showed the same late foreground write on the water arena (`0x15`) in MVS Turbo. At frame 2443, the foreground relay at `$2F83D4` moved sprite 300 from X=29 to X=37 on visible scanline 16. That case was still open in the Saw kit; see the Water update below.

Run `tools/mame/test_modes.py --compact-banks --case decor_16 --background-speed turbo` with the rebuilt kit and BIOS paths. Add `--background-start 2280` or `--background-start 2360` for the two alternate starts. Set `WHPR_PACKED_PALETTES=1` to check the reserved palette indices as well.

#### Decor observer regression gates

Use `--packed-palettes` (or `WHPR_PACKED_PALETTES=1`) with every alternate-start replay of the current compact kit. The runner explicitly propagates this option even when overriding the start frame and rejects a missing, duplicated or nonzero reserved-palette result. Stale shell speed and capture settings no longer leak into decor runs.

Each replay now verifies the requested speed on every active frame, including Standard, and independently checks the structured foreground, trap, sprite-pool, raster and cage counters before accepting a PASS. `scenario-results.json` retains the start frame, requested speed, palette-check setting and decor and floor metrics, including failures. Keep a separate output directory for each BIOS, speed and start frame.

The ROM-free Lua observer regression (`python tools/mame/test_decor_probe.py`) injects the reported water-foreground condition (sprite 300, line 16, X=29 to 37), confirms that the same write during blanking is allowed, and checks offscreen, X-wrap and incorrect-speed controls. These synthetic tests validate the observer, not the game or hardware. These test improvements did not change the IPS archive at the time. The Water relay is addressed in the subsequent update below; the residual Saw combat offsets remain open.

### Water arena floor and foreground

The Water program bank (selector 2) now invokes the existing paired-line floor handler only for stage `0x15`. Its native VRAM resume path reuses the already-qualified Saw code; the stage check leaves Cage (`0x1C`) on its previous non-paired floor handler. Both paths move the foreground copy ahead of B2_POS in the shared bank. The update changes 204 bytes in P2; P1 and all graphics and audio chips are identical to the preceding compact kit `b8a8707`. [Stage gate](../src/asm/water_raster.s) · [Reproducer](../tools/build/water_raster.py).

MAME 0.276, UniBIOS 4.0 (AES) and Europe BIOS (MVS), identical 1,021-active-frame pans starting at frame 2300:

| Profile | Previous floor peak | Updated floor peak | Frames over 8 px before → after |
|---|---:|---:|---:|
| AES Standard | 12 | 6 | 1 → 0 |
| AES Turbo | 14 | 8 | 2 → 0 |
| MVS Standard | 8 | 5 | 0 → 0 |
| MVS Turbo | 8 | 4 | 0 → 0 |

All four updated pans had zero late visible foreground changes, trap changes, invalid VRAM resumes, out-of-table floor writes or references to reserved palette slots. The specific MVS Turbo sprite 300 update at scanline 16 is no longer observed.

All 12 Water pans (four profiles at starts 2280, 2300 and 2360) passed, with peaks of 4–8 px and zero frames above 8 px. Reproduce with `tools/mame/test_modes.py --compact-banks --case decor_15 --packed-palettes --background-speed turbo --background-start 2360`, providing the appropriate MAME, ROM and BIOS paths; repeat for Standard and both BIOS profiles. [Machine-readable evidence](evidence/water-2026-12-15.json).

The same 718-update-frame P1 special-move routes in stage 15 also measured 719 distinct raster frames per replay:

| Profile / special | Peak floor px before → after | Missed game updates before → after |
|---|---:|---:|
| AES Shark Upper | 3 → 2 | 16 → 0 |
| MVS Shark Upper | 4 → 3 | 15 → 0 |
| AES Shark Knuckle | 1 → 1 | 43 → 0 |
| MVS Shark Knuckle | 1 → 1 | 39 → 0 |

There were no frames over 8 px, invalid VRAM resumes or writes outside the floor table in the four updated combat routes. These are deterministic emulator samples, not a proof over all fighters and moves.

A separate attempt to expand the Saw native resume classification was **not included**: the AES P1 Shark Knuckle replay increased the peak from 10 to 18 px even though other routes improved. The published Saw code is unchanged. The residual combat offsets and physical-console validation remain open.

Both original WHP input variants rebuilt all 24 components with identical standard and C32 NEO SHA-256 values; MAME `-verifysoftware neogeo` accepted both. The separate full export audit from version A also passed the independent BackBit and Darksoft reconstruction, overwrite protection and rejection of a damaged kit. The IPS base, C-ROM and audio patches, and C32 overlay remain byte-identical. The new P2 changes do not overlap the C32 overlay. The C32 replay on each BIOS matched all 20 reference checkpoints and all 20 alias/no-alias pairs, including identical SCB1 and tile placement traces. The standard reference reproduced the alias on 16 of 20 checkpoints on each profile. This is simulated, not physical NeoSD qualification.

The full eight-arena, two-speed, two-BIOS sweep completed 32 pans. All four Water and all four Cage pans passed; the six other arenas retained exactly their previous peak floor offsets (see the Saw comparison above). The total was 22 passes and 10 pre-existing floor-limit failures on stages 17, 19, 1A and 1B. No new visible foreground, trap, offscreen, invalid VRAM resume or reserved-palette alerts were observed. The complete kit is therefore a targeted Water correction, not an all-stage raster resolution.

### Additional arena floor timing

The two compact program banks for stages `0x19`, `0x1A` (Satellite Beam) and `0x1B` (Skinhead) now install the same paired-row floor handler and proven native resume code as the earlier Saw/Water update. This changes exactly 326 bytes of P2: 163 in selector 5 and 163 in selector 6. P1, selectors 1–4, graphics, FIX, audio and music are byte-identical to the Water kit `c6ccbf1`. No foreground copying or trap logic was changed. [68000 hooks](../src/asm/late_arena_raster.s) · [Local reproducer](../tools/build/late_arena_raster.py).

MAME 0.276, UniBIOS 4.0 and Europe BIOS, 1,021 active frames per panorama. The reference is the preceding Water kit; the initial comparison used a candidate with a separate stage-17 install experiment in P1, which did not execute on these three stages and is not included in the published P1.

| Stage | AES Standard | AES Turbo | MVS Standard | MVS Turbo |
|---|---:|---:|---:|---:|
| `0x19` | 12 → 5 px | 13 → 5 px | 8 → 5 px | 12 → 5 px |
| `0x1A` | 10 → 5 px | 12 → 5 px | 11 → 5 px | 7 → 5 px |
| `0x1B` | 8 → 3 px | 12 → 4 px | 10 → 5 px | 10 → 5 px |

The 12 primary comparisons plus 12 Turbo runs starting at frames 2280 and 2360 all passed on the three stages. A complete new run of the reconstructed **published** program independently reproduced all 12 primary results. Across the 32 primary pans, 31 passed (previously 22); the only remaining floor-limit failure is AES Turbo stage 17 (14 px). All 20 primary pans of the five unchanged arenas retained their previous maximum offset and all 60 matched image checkpoints were byte-identical. [Machine-readable evidence](evidence/late-arenas-2026-12-15.json). Alternate peaks were 3–8 px; zero frames over 8 px, invalid VRAM resumes, out-of-table floor writes or references to reserved palette slots. All six trap/stage scenarios (19 and 1A trap collisions, 1B stage loading, each BIOS) passed.

Using the exact final program, all six 718-update-frame P1 Shark Knuckle replays (three stages, both BIOS profiles) reached the move, recorded 719 measured raster frames, a peak of 1 px, no missed game updates, no outside-table writes, no invalid VRAM resumes and zero reserved-palette sprite writes. The combat runner now has an explicit `--packed-palettes` gate: the flag is propagated into MAME, and a missing, duplicated or nonzero verdict fails the replay. Previous combat runs that omitted this verdict cannot be used to claim palette qualification.

The separate Saw native-resume change was again rejected: the AES P1 Shark Knuckle peak rose from 10 to 12 px and P2 had more frames above 8 px. Pairing stage 17 unconditionally also raised the AES Standard peak from 6 to 10 px. A subsequent stage-17 Turbo-only install, rerun with lower emulator concurrency, passed the four primary pans (AES Standard/Turbo 6/8 px; MVS Standard/Turbo 8/7 px). That variant still needs alternate starts, combat, and shared-bank Jungle regressions. All these stage-16/17 candidate changes remain excluded from the kit. The previously qualified Saw, Water and Jungle banks are unchanged.

Both original WHP inputs rebuilt all 24 components with identical standard and C32 NEO SHA-256 values; MAME `-verifysoftware neogeo` accepted both. The IPS base, all C/S/M/V patches and the C32 overlay are unchanged, and the new P2 writes are disjoint from the C32 overlay. The independent export audit also passed BackBit and Darksoft reconstruction, damaged-kit rejection and overwrite protection. The Satellite Beam C32 replay on each BIOS matched all 20 reference checkpoints and all 20 C32 alias/no-alias pairs, including the SCB1 and tile placement trace. Emulator results do not replace physical NeoSD, MiSTer, AES and MVS validation.

### Jungle raster follow-up — 2026-12-16

The input-decoder fix in `c719c38` was the reference for this investigation.
Both locally reconstructed stock inputs (A and B) reproduced the same 24 chip
images from that previous kit. Its fingerprints are preserved in the
[machine-readable reference evidence](evidence/jungle-2026-12-16.json). In MAME 0.276 the 32 primary
arena pans (all eight arenas × AES/UniBIOS 4.0 and MVS/Europe × Standard/Turbo)
produced 32,671 measured active frames and 1,259,875 measured floor samples.
25 of 32 replays meet the existing 8 px floor limit; all 32 completed the
decor, VRAM and reserved-palette diagnostics. No foreground/trap/offscreen
errors, outside-table writes, bad VRAM resumes or reserved-palette writes
were recorded.

| Arena | AES Standard | AES Turbo | MVS Standard | MVS Turbo |
|---|---:|---:|---:|---:|
| `0x15` | 5 | 5 | 5 | 5 |
| `0x16` | 8 | 6 | 5 | 5 |
| `0x17` | 7 | 10 | 8 | 10 |
| Jungle `0x18` | 5 | 5 | 10 | 10 |
| `0x19` | 5 | 5 | 5 | 9 |
| `0x1A` | 5 | 5 | 5 | 5 |
| `0x1B` | 10 | 10 | 5 | 5 |
| `0x1C` | 0 | 0 | 0 | 0 |

Values are maximum observed floor offset in pixels, not a per-frame hardware
guarantee. At MVS Turbo frame 2942, the raster skips both paired updates at
scanlines 217 and 219, interrupted at PCs `$D414` and `$E9D2`. The latter
leaves floor X=112 versus the intended second-row X=122. Two traced
interruptions at `$E9D2` next access VRAM by setting a fresh address at
`$FB7A`, but classifying a resume as safe is not sufficient: the timing
cost of the classifier can move missed writes elsewhere.

**No candidate qualified in this initial diagnostic batch.** A HUD fallback in selector 4 reduced
Jungle's primary MVS Turbo peak to 8 px, but stage 17 went from 10 to 13 px
and from 2 to 11 frames above 8 px in MVS Turbo. A shared P1 fallback reached
5 px in that Jungle replay, but raised Water AES Turbo from 5 to 10 px and
Jungle AES Turbo at alternate start 2280 from 6 to 15 px. The isolated
selector-4 copy avoided modifying shared P1 yet failed alternate Jungle
replays; adding verified address-recovery cases still left 9 px in the
primary MVS Turbo replay. A guarded RAM skip interception reached 34 px on
an alternate AES Turbo pan and was rejected. The paired floor installer
is shared by several arenas; changing the common classifier can alter
other stage timings even when program assets are unchanged.

The official IPS, patcher, program and all graphics/audio data remained
unchanged at the end of that diagnostic batch. A subsequent code change needed latency-aware stage-local
classification; it must pass the primary matrix, alternate starts 2280
and 2360, combat cadence and the following stage transition, not just
one successful Jungle pan. The alternate AES Standard run at 2360 reached
only 1,015 measured frames (1,016 active) and is marked incomplete by the matrix runner.
Physical hardware qualification remains open.
The new [matrix runner and comparator](ARENA_RASTER_ASSERTIONS.md#reproducible-arena-matrix-compact-ips-sets)
retains failures rather than hiding them, rejects incomplete observations
and checks peaks even within the limit. [Measured reference and rejection
evidence](evidence/jungle-2026-12-16.json).

### Jungle stage-local HUD raster threshold

The narrow fix leaves the native fixed-P1, paired raster writer, shared
classifier and every other P2 bank byte-identical. Selector 4 now installs
the usual RAM raster code and, **only for Jungle (0x18)**, writes `$E9CC`
instead of `$EAC6` into the low immediate word at `$10EB1C`. The stage's
RAM classifier at `$10EB18` uses the existing `cmpi.l` and branch: no new
instruction, timer change, or register restore is performed in the IRQ
handler. This newly accepts interrupted PCs in `[$E9CC,$EAC6)` via the
existing paired midpoint writer. The stage-local installer is assembled
at `$2FFE9C` in selector 4's generated unused tail. Three hook bytes and
76 installer bytes change, exclusively in P2; the fixed P1, C/S/M/V ROMs
and C32 overlay are unchanged. The guard checks the entire 292-byte
reserved tail, the old install hook and native classifier before writing.
[Reproducer](../tools/build/jungle_hud_raster.py).

The native stage installer restores the original RAM classifier before
each new arena; stage 17 retains the original threshold and instruction
sequence. On MVS Turbo frame 2942, the second affected update at `$E9D2`
now writes at 350 CPU cycles, with actual X=121 / expected second-row
X=122; its maximum paired error is 2 px instead of 10. Across the 11
complete Jungle replays, the two HUD sites E9CC/E9D2 changed from 76
skipped interrupts in 152 sampled rows to no skipped updates in 158 rows.
The detailed primary MVS trace recorded 19 newly accepted interruptions,
all taking 350 cycles, followed by a fresh native VRAM address selection
(6 at FB7A and 13 at 2F8BD2); independent bus tracing additionally
observed a newly safe VBlank at EA10 resuming with a fresh address.
These results cover the observed ordinary gameplay paths, not all BIOS,
debug, or hardware states.

| Profile | Start frame | Peak px before → after | Frames >8 px before → after | Max ack→write cycles before / after |
|---|---:|---:|---:|---:|
| MVS Turbo | 2300 | 10 → 8 | 1 → 0 | 754 / 754 |
| MVS Turbo | 2280 | 10 → 5 | 2 → 0 | 754 / 754 |
| MVS Turbo | 2360 | 10 → 8 | 4 → 0 | 754 / 754 |
| AES Turbo | 2300 | 5 → 5 | 0 → 0 | 840 / 840 |
| AES Turbo | 2280 | 6 → 6 | 0 → 0 | 840 / 840 |
| AES Turbo | 2360 | 5 → 5 | 0 → 0 | 754 / 754 |
| MVS Standard | 2300 | 10 → 7 | 1 → 0 | 754 / 754 |
| MVS Standard | 2280 | 10 → 9 | 2 → 1 | 754 / 754 |
| MVS Standard | 2360 | 10 → 5 | 1 → 0 | 754 / 754 |
| AES Standard | 2300 | 5 → 5 | 0 → 0 | 840 / 840 |
| AES Standard | 2280 | 5 → 5 | 0 → 0 | 754 / 754 |

All six Turbo replays meet the 8 px limit and all 11 comparable Jungle
replays retain their maximum acknowledgement-to-write latency. No new
VRAM, reserved-palette or foreground/trap/offscreen errors were observed.
The independent MVS Standard 2280 `$BE1C` interruption (frame 2384,
line 216, X=63 vs 72) still produces the same 9 px peak; this is a known
remaining issue rather than a new regression. The AES Standard 2360
baseline and candidate were both incomplete (1,016 active and 1,015 measured
frames, not 1,021 active) and are excluded from the strict comparison. In
that partial observation the independent BE1E 10 px error at frame 2852,
line 209 is identical to the predecessor; all nine checkpoint files and
the maximum latency are unchanged.

The complete matrix covers 32 primary and 7 comparable alternate
replays. The primary passes increase from 25/32 to 27/32 and alternate
passes from 3/7 to 6/7 (33/39 overall versus 28/39). Frames above 8 px
decrease from 18 to 8 across these 39 replays, with zero new regression
flags, unchanged timer reload and unchanged maximum IRQ acknowledgement-to-write
latency in every case. All 117 captured images and all 351 checkpoint
file hashes match their respective reference, including 84 images/252 files
in the 28 non-Jungle replays. All non-Jungle floor peaks, over-limit frames,
safety verdicts and latency maxima are unchanged. Twenty-seven of 28
non-Jungle cases have identical complete numeric diagnostics on the
first comparison. MAME's two-sample observation difference on MVS Turbo
Cage (1C) disappeared on a paired rerun (both 35028 samples, zero px).
A paired Water MVS Turbo rerun likewise reproduced identical raw traces;
the two-sample EACA/EACE wait-PC histogram redistribution on stage 19
does not alter any floor/error/capture metrics. All 56 unrelated-arena
floor-error and VRAM-error trace files match byte for byte. Remaining
primary failures are the two stage 17 Turbo profiles, stage 19 MVS Turbo
and both stage 1B AES profiles, all pre-existing and unchanged.
[Machine-readable comparison](evidence/jungle-latency-2026-12-16.json).

The four 718-frame native-Turbo combat replays for Kidd's Shark Knuckle and
Shark Upper preserve or improve cadence (missed updates AES 51→51 and 27→27;
MVS 51→50 and 27→27). Peak floor error is AES 6→6 and 8→8; MVS 6→6 and
7→4; maximum acknowledgement-to-write is 754 cycles in every replay.
The accelerated Continue fixture explicitly routed Jungle→Exploding Spike
using the existing stage-selection latch on AES and MVS. Both clock
reveals and Continuations passed; the threshold monitor recorded only
E9CC in active Jungle IRQ/VBL and EAC6 on stage 17. A further replay of
the reconstructed A export under MVS Turbo passed the same checks.
The [transition monitor](../tools/mame/jungle_threshold_transition.lua)
checks the actual RAM word and opcode at every observed active IRQ/VBL
rather than relying solely on static source.

Both supported input ROM variants reconstruct identical 24 chips, standard
NEO and C32 NEO with the fingerprints above. MAME software audits,
independent BackBit/Darksoft exports, old-kit compatibility and IPS integrity
guards passed. The MVS C32 Jungle replay passed all four variants
(reference, reference alias, C32, C32 alias), all 20 C32 alias/no-alias
image comparisons and identical SCB1/placement traces. This does not
replace NeoSD, MiSTer or original AES/MVS hardware validation.

### Jungle stage-local SCB2 fill restoration

This update is based on the published `003d840` Jungle HUD threshold kit.
The stage-local installer still restores the original RAM raster handler
before each stage. Only for Jungle (`0x18`) does its classifier pointer
at `$10EB0C` now select the 142-byte shared P1 classifier clone at
`$2FFEE8` in selector 4. The clone is byte-identical except for a single
branch displacement selecting a 28-byte SCB2 handler. For the native
write at `$BE1C` the resume address is the saved D0 word + D4.w - D5.w;
at the subsequent DBF `$BE1E`, one word has already been written, so
add one. The native sprite loop uses VRAM modulo +1. The existing checked
writer at `$2F9FB0` restores the calculated address. The final DBF iteration
exits to a fresh address write. For the other PCs in the former BE range,
re-enter the original classifier at `$2F9E48` with exactly its original
PC-relative offset and flags (six CPU cycles less than the preceding
reload/subtract path). All other classifier paths have identical
instruction sequences and clocks. The original P1 helper is unchanged.
The 246-byte total installer/clone/extension fits the reserved 292-byte
tail, with 46 bytes before the existing clock helper. **173 P2 bytes**
change relative to `003d840`; all 23 other chips and the existing C32 IPS
overlay are identical. [Guarded reproducer](../tools/build/jungle_be1_raster.py).

MAME 0.276: the original 39 complete pairs and two additional complete
AES Standard Jungle starts (2340, 2350) produce 41 complete paired
replays, 41,860 measured candidate frames and
1,603,249 measured candidate floor samples. 13/13 complete Jungle
pans meet the 8 px assertion (before 12/13). All 28 non-Jungle
cases have unchanged floor peak, over-limit counts, timer and maximum
acknowledgement-to-write latency; the five previous failing profiles are
retained, not silently counted as passes. There are 36/41 total passes
(before 35/41) and 8→7 frames over 8 px. No new
VRAM, palette, out-of-table or decor errors were detected. 123/123 PNG
checkpoints and 369/369 total checkpoint hashes are identical. On MVS Water, two initially observed
clean wait-PC histogram shifts (two and four samples) disappeared on paired
replays; raster, floor-error and VRAM-error TSV files and captures match.

| Jungle profile | Start frame | Peak px before → after | Over 8 px frames | Max ack→write cycles |
|---|---:|---:|---:|---:|
| AES Standard | 2280 | 5 → 5 | 0 → 0 | 754 / 754 |
| AES Standard | 2300 | 5 → 5 | 0 → 0 | 840 / 840 |
| AES Standard | 2340 | 5 → 5 | 0 → 0 | 754 / 754 |
| AES Standard | 2350 | 5 → 5 | 0 → 0 | 754 / 754 |
| AES Turbo | 2280 | 6 → 6 | 0 → 0 | 840 / 840 |
| AES Turbo | 2300 | 5 → 5 | 0 → 0 | 840 / 840 |
| AES Turbo | 2360 | 5 → 5 | 0 → 0 | 754 / 754 |
| MVS Standard | 2280 | 9 → 5 | 1 → 0 | 754 / 754 |
| MVS Standard | 2300 | 7 → 7 | 0 → 0 | 754 / 754 |
| MVS Standard | 2360 | 5 → 5 | 0 → 0 | 754 / 754 |
| MVS Turbo | 2280 | 5 → 5 | 0 → 0 | 754 / 754 |
| MVS Turbo | 2300 | 8 → 8 | 0 → 0 | 754 / 754 |
| MVS Turbo | 2360 | 8 → 5 | 0 → 0 | 754 / 754 |

The specific BE1C/BE1E sites yielded 40→42 measured paired rows and 20→0
skipped IRQs across the 11 original complete Jungle pans; the site peak
fell 9→3 px. The two extra complete AES Standard pans remove another
four skips. The partial AES Standard 2360 replay (1,016 active / 1,015
measured frames in both revisions) removes BE1E's 10 px defect and measures
5 px overall, but is **excluded** from the complete matrix. In the three
focused detailed traces all 14 candidate BE1C/BE1E interrupts wrote at
628 cycles; the derived address matched actual pre-IRQ and next native
access in every observed row. The 56,265 common already-serviced writes,
matched by frame, raster line, interrupted PC/SR and write PC, had exactly
the same measured cycle count. No common interrupted-PC/write-PC latency
range increased in those traces. This measures acknowledgement-to-write,
not physical hardware wait states or universal IRQ execution duration.

The four 718-frame Kidd native Turbo combat routes retain exactly the same
cadence, floor metrics and latency as `003d840`. Both AES and MVS Turbo
Continue tests restored the native `$2F9E3E` pointer and EAC6 threshold on
stage 17 before enabling RASOK; the 122,167 active IRQ2/VBlank observations
also checked the live mapped selector-4 ROM signatures. All nine install
word writes per system occurred with RASOK=0. The selector register tap
recorded AES writes; the MVS tap did not capture writes, so the mapped
signature check is the direct evidence in MVS. Separate soft resets during Jungle bank 4 on
MVS Europe and AES Japan return to bank 0 and reach 240 Normal fight frames
without overlay leakage or errors. [Monitor](../tools/mame/jungle_scb2_transition.lua).

The jump direction regression compares 28 Turbo Jungle trials per ROM
(AES/MVS, P1/P2) and all 2,060 frame rows and delay event files match.
All tested jumps launch in the commanded direction without a nonzero
native delay. The strict result is 24/28 on each revision: the same P2
horizontal-first forward trial suffers post-landing damage and the same
P2 walk/back trial encounters the arena edge on both systems. These four
fixture limitations are not new direction failures.

Stock A and B rebuild the identical 24 chips, compact standard and C32
NEO, MAME, BackBit and Darksoft output. 138 automated tests pass, including
source assembly equivalence, exact-byte guards, old kit compatibility and
tamper rejection. NeoSD C32 MVS Jungle passes all four normal/alias cases;
all 20 standard/C32 and 20 C32 alias/no-alias PNG comparisons match.
Original hardware and the incomplete AES observation remain open.
[Machine-readable comparison](evidence/jungle-scb2-2026-12-16.json).

### Residual arena stage-local raster recovery

The reference is the published Jungle SCB2 kit `61a2ba2`. The new
program changes exactly **212 P2 bytes** (136 in selector 4 and 76 in
selector 5); fixed P1 and all 22 other ROM components remain byte-identical.
The existing NeoSD C32 overlay has 1,099 records; none intersects the
changed raw P2 byte offsets, and applying it preserves exactly the same
212-byte delta. The stock base IPS and C32 overlay are unchanged.

Selector 4 is shared by Exploding Spike (`0x17`) and Jungle (`0x18`).
The normal installer still restores the original RAM handler before
stage activation. The bank-4 prefix replaces the long JSR with a short
BSR.W and extends the stage-18 conditional branch. Jungle falls through
into the original setup at the same address, including its unchanged
final tail JMP. The alternate local installer checks **stage 0x17 only**
before switching the RAM classifier and retaining the interrupted PC
in its busy diagnostic. The native negative PC ranges `$BF54–$BF95`
and `$C08E–$C0AB` prepare sprite data and will set a fresh VRAM
address before the next data access. Recover the formerly skipped floor
write through the original checked writer. The earlier native accepted
paths use latency-balancing shims and preserve the original continuation
state. Unlike the rejected V4 prototype, which overwrote palette D7
reservation bytes, the final selector-4 code uses only verified
`.org` padding, the generated corner-script tail and a lookup-table
reservation after its RTS. D7 and all existing palette allocations are
unchanged. The Jungle SCB2 classifier, HUD threshold, native handler
bytes and final installer jump are untouched. The other selectors are unchanged.

Selector 5 is shared by `0x19` and Skinhead (`0x1B`). After the original
signed-negative native PC dispatch has excluded the P1 compressed-map
range, redirect only that former fallback. Recover the exact `$BCD4`
SCB3 clear with the saved D0 word (twice the preceding index) shifted
right and increased by `$8201`; VRAM modulo is +1. The native paths
at `$BE66`, `$C1B2` and `$C2A6` start fresh-address operations, and
therefore take the existing checked no-restore continuation. The two
new local dispatch branches retain the 80-cycle former fallback on
all other negative PCs. No other native accepted path, IRQ entry, P1
or timer-reload code is modified.

The independent focused MAME 0.276 pans compare the original `61a2ba2`
and exact acceptance candidates V5c (selector 4) and V3 (selector 5)
composing this build. The rejected V4 results are not used in this table. All primary
cases below use the 2300-frame start and the 8 px floor assertion.
The measured maximum acknowledgement-to-write cycle counts are shown
as before → after; these measure the IRQ write phase, not full IRQ
runtime or real hardware wait states.

| Arena | Profile | Peak px before → after | Max ack→write cycles before → after |
|---|---|---:|---:|
| `0x17` | AES Standard | 7 → 6 | 646 → 646 |
| `0x17` | AES Turbo | 10 → 7 | 646 → 646 |
| `0x17` | MVS Standard | 8 → 8 | 646 → 646 |
| `0x17` | MVS Turbo | 10 → 8 | 646 → 646 |
| `0x19` | AES Standard | 5 → 5 | 790 → 790 |
| `0x19` | AES Turbo | 5 → 5 | 1022 → 1022 |
| `0x19` | MVS Standard | 5 → 5 | 790 → 790 |
| `0x19` | MVS Turbo | 9 → 5 | 1042 → 1042 |
| `0x1B` | AES Standard | 10 → 5 | 1022 → 1022 |
| `0x1B` | AES Turbo | 10 → 6 | 1048 → 1048 |
| `0x1B` | MVS Standard | 5 → 5 | 790 → 790 |
| `0x1B` | MVS Turbo | 5 → 5 | 1022 → 1022 |

The detailed selector-5 traces record 81,054 common serviced writes
for `0x19` and 86,957 for `0x1B` in the four primary profiles, each
with identical measured acknowledgement-to-write cycles. The Skinhead
2200-series alternate-start traces (2280 and 2360) extend the matching
common write count to 171,044 for that arena, with zero changed or lost
already-serviced writes. Its AES Turbo start 2360 peak improves 9→6 px
with an unchanged maximum of 1,022 cycles; the four selected alternate
starts all meet the threshold. This previously failing 2360 alternate
was also rerun on the **combined final candidate** with 1,021 measured
frames, nine identical capture hashes and zero VRAM/palette/decor
integrity failures ([combined stress evidence](evidence/residual-final-stress-1b-2026-12-16.json)). The final V5c AES Turbo Exploding Spike
2280 alternate improves 10→8 px (one over-limit frame removed) with the
maximum unchanged at 646 cycles. The four primary traces and this
alternate compare **125,799 common serviced writes**, matched by frame,
raster line, interrupted PC/SR and writer PC, with exactly equal latency.
All 57 newly serviced target rows write at 458 or 482 cycles and the next
native VRAM access is a fresh address write. The original stage-17 AES Turbo
2300 detailed trace is one measured frame
short of the complete window and must not be counted in the complete
matrix unless its independent rerun finishes. The focused traces include
no new invalid VRAM resumes, out-of-table or reserved-palette writes.

[Independent focused evidence: stage 17](evidence/residual-stage17-v5c-2026-12-16.json) · [stage 19](evidence/residual-stage19-v3-2026-12-16.json) · [stage 1B](evidence/residual-stage1b-v3-2026-12-16.json) · [exact combined component fingerprints](evidence/residual-merged-fingerprints-2026-12-16.json) · [independent static D7 and Jungle audit](evidence/residual-v5c-static-2026-12-16.json).

An independent detailed comparison of all 12 target-stage primary profiles
uses the exact byte-equivalent component program banks from V5c/V3;
the six combined P2 slices and the other 23 chips were verified exactly.
It records **274,173 common accepted writes, all at the same cycle count**,
zero lost common writes, 32 newly serviced common interrupted-PC events,
and all 108 checkpoint files identical. This is separate from the
coarser complete matrix and is not an extra additive sample count.
[Component latency](evidence/residual-final-component-latency-2026-12-16.json) ·
[ROM slice equivalence](evidence/residual-final-component-equivalence-2026-12-16.json).

The complete combined MAME 0.276 matrix covers 41 cases (32 primary
arena/profile/speed combinations plus nine additional Jungle starts).
All 41 candidate pans meet the 8 px floor assertion, compared with
36/41 in the baseline. This recovers all five previous failing profiles
without a new failure. The candidate covers 41,861 measured frames and
1,603,249 floor samples, with zero over-limit frames, zero invalid VRAM
resumes, zero out-of-table or reserved-palette writes. The timer reload
values match and measured maximum acknowledgement-to-write latency never
increases. All 123 PNG checkpoints and all 369 total checkpoint hashes
match. The 13 Jungle cases and all 16 cases on the four unaffected arenas
meet the threshold. The strict differential gate is qualified, with no
blockers. The initial minor Jungle MVS Turbo 2280 trace difference is
accounted for by an exact paired reproduction. On unaffected Satellite
Beam MVS Turbo, an initial four-sample idle-PC histogram shift (EACA ↔
EACE) is retained in the evidence; five baseline reruns and an independent
final-candidate rerun match the archived trace exactly, with equal floor,
cycle maximum, safety and checkpoints throughout.
[Complete matrix summary](evidence/residual-final-matrix-aggregate-2026-12-16.json) ·
[Comparison](evidence/residual-final-matrix-comparison-2026-12-16.json) ·
[Strict gate](evidence/residual-final-matrix-qualification-2026-12-16.json) ·
[Raw-run summary](evidence/residual-final-matrix-summary-2026-12-16.json) ·
[Satellite paired replay](evidence/residual-final-satellite-replay-2026-12-16.json).

The MVS C32 diagnostic on the final NEO pair passes all 11 static checks
and all 12 executions (three corrected arenas in ordinary NEO, ordinary NEO
with simulated 32 MiB alias, C32 and C32 alias variants). All 60 standard/C32 and 60
C32 alias/no-alias PNG comparisons match. All three C32 SCB1 and placement
trace pairs match exactly; no tile address remains to investigate. The
normal export under the simulated alias changes 48 captures, verifying
that the control is meaningful. This is a MAME address-alias simulation,
not a physical NeoSD qualification. [C32 evidence](evidence/residual-final-c32-2026-12-16.json).

Two accelerated solo Continue routes `0x17 → 0x18` and `0x18 → 0x19`
on the final ROM both pass the character/speed selection return, clock,
stage signature and active-bank guards. The first route observes the
stage-17 EAC6 threshold, `$2F7DAE` classifier and `4A80` busy result,
then the Jungle E9CC threshold, `$2FFEE8` classifier and `7001` result.
The second restores the native EAC6 threshold, `$02F1FA` classifier and
`7001` busy result when entering stage 19. Across the two routes all
25 monitored installer writes and mapped bank checks pass; no active-bank
writes or invalid signature events occur. The MVS bank-register tap does
not observe writes, so mapped ROM signatures are the direct evidence.
The previous soft-reset fixtures remain recorded above; this update's
new transition evidence is specifically these two Continue routes.
[Transition evidence](evidence/residual-final-transitions-2026-12-16.json).

The IPS installer rebuilds the exact 24 candidate chip payloads from each
supported stock (A and B); the normal and C32 NEO, MAME, Darksoft and
BackBit exports match across the two sources. Both MAME software audits
and independent flash-export checks pass. The previous `61a2ba2`
IPS kit still rebuilds all six outputs exactly with the new patcher;
existing output files cannot be overwritten. The isolated release audit
passes the static checks, all 143 automated tests and stock rebuild;
ROM-free guards also pass with Python assertions disabled. All nine freshly linked
68000 payload sections (including the new stage-specific bank-4 prefix)
match the candidate bytes, with pinned P1 and old/new P2 SHA-256, exact
old bytes, region and changed-byte guards.

[Guarded reproducer](../tools/build/residual_arena_raster.py) ·
[Exploding Spike source](../src/asm/residual_arena_spike.s) ·
[Selector 5 source](../src/asm/residual_arena_selector5.s).
To cross-check the optional source payloads independently (GNU binutils
for m68k, temporary scratch directory and exact prior `61a2ba2` patched
program files from your own stock ROM), use:

```sh
m68k-linux-gnu-as -m68000 -o spike.o src/asm/residual_arena_spike.s
m68k-linux-gnu-ld --section-start=.spike_class=0x2f7dae \
  --section-start=.spike_install=0x2fff92 --section-start=.spike_prefix=0x2ffe9c \
  --section-start=.spike_shim1=0x2f9bb8 --section-start=.spike_shim2=0x2f9bbe \
  --section-start=.spike_shim3=0x2f88f8 --section-start=.spike_shim4=0x2faa34 \
  --defsym native_fast=0x2f9e50 --defsym native_write=0x2f9fb0 \
  --defsym native_high=0x2f9fde --defsym native_safe=0x2f9ffa \
  --defsym native_compressed=0x2f9f98 --defsym native_install=0x2f9d66 \
  -e spike_prefix -o spike.elf spike.o
for section in prefix class install shim1 shim2 shim3 shim4; do
  m68k-linux-gnu-objcopy -j ".spike_$section" -O binary spike.elf "spike_$section.bin"
done
m68k-linux-gnu-as -m68000 -o selector5.o src/asm/residual_arena_selector5.s
m68k-linux-gnu-ld --section-start=.pad=0x2f877e \
  --section-start=.extra=0x2fafcc -e 0x2f877e -o selector5.elf selector5.o
m68k-linux-gnu-objcopy -j .pad -O binary selector5.elf selector5_pad.bin
m68k-linux-gnu-objcopy -j .extra -O binary selector5.elf selector5_extra.bin
python3 tools/build/residual_arena_raster.py whpr-p1.p1 whpr-p2.p2 corrected.p2 \
  --payload spike_prefix spike_prefix.bin --payload spike_class spike_class.bin \
  --payload spike_install spike_install.bin --payload spike_shim1 spike_shim1.bin \
  --payload spike_shim2 spike_shim2.bin --payload spike_shim3 spike_shim3.bin \
  --payload spike_shim4 spike_shim4.bin --payload selector5_pad selector5_pad.bin \
  --payload selector5_extra selector5_extra.bin
```

The source reproducer modifies P2 only and refuses unknown ROM versions,
repeat application or a mismatched linked payload. Physical AES/MVS,
NeoSD and MiSTer testing remains open. The measured floor limit in these
replays is 8 px; zero latency regression in sampled data is not a proof
for all possible gameplay paths or hardware timing.

## Death Match Continue

The character selector now shuts down the Death Match raster and restores program bank 0 before entering the native WHP selection routine. The previous kit triggered a native 68000 address error on `$10082001` when continuing from Satellite Beam. The corrected program returns to character selection and the next fight under MAME. [Issue #7](https://github.com/nic034/worldheroesperfectR/issues/7)

| File | SHA-256 |
|---|---|
| `WHPR_IPS.zip` | `4ffc7693bd88506ea764806a30f3b224759014979683f19ddb265aa119432057` |
| `WHPR.neo` | `93e1d772a8ddf03d25a1cca3b925f0199113c44f7a7859823ae5644fed1ae060` |
| `WHPR_NeoSD_C32.neo` | `df2cc637e6c2efa7060f2984e654279be0d4e1ec440bdff07413af9e49533d0d` |

The kit accepts version A (the legacy `WHP.zip` dump) and version B (the MAME WHP set, tested as `whp_v2.zip`). The six differing C-ROMs determine the version. The patcher transforms the legacy C-ROMs and verifies the already normalized MAME C-ROMs by size, CRC32 and SHA-1. Both inputs produced matching contents in all six output files through the graphical patcher and the CLI. MAME verified all 24 chips in each rebuilt `whpdm` set. A damaged C-ROM, a mixed A/B set and a duplicate required chip were rejected.

### Version B MAME replay

MAME 0.276 ran the kit reconstructed from B on AES with UniBIOS 4.0 and on MVS with the Europe BIOS. The title test checked the reveal, the flare and the title's sprite cleanup. The start replays entered NORMAL and Death Match and verified the fixed program window and selectors 0–6 on both systems.

| Check | Observation |
|---|---|
| Menus and transitions | Captures cover character selection, MODE SELECT, the VS portraits and the arena intro. The MVS LEVEL/CREDIT text is dark at the bottom of MODE SELECT. At the sampled frame, the entire screen matched the previous kit pixel for pixel and matched again after Continue. |
| Eight Death Match arenas | All stages `0x15`–`0x1C` opened in the expected bank on AES and MVS. All five offensive trap tests passed on each system. |
| Wins and losses | All 32 replays passed, one win and one loss in every arena on each system. The fixture selected the stage and accelerated the knockdown. The game drew the victory, bonus and loss screens. The loss replays pressed Continue, returned through character and mode selection and sustained 120 frames of the next fight. The exception observer recorded zero address or illegal-instruction errors. The four separate AES and MVS solo and versus Continue routes also passed. |
| Natural loss | As a separate MVS replay, an unforced defeat in Satellite Beam returned to the next fight after Continue. An expiry replay verified Game Over with selector 0 and the Death Match raster disabled. |

The 38-scenario suite passed 31 checks on AES and 30 on MVS. The same background and raster assertions failed on the previous title kit with both sources, seven on AES and eight on MVS. The measured floor displacement reached 17 px on AES and 37 px on MVS. The `0x1C` failure on MVS was a write outside the floor table. The three music checks in the suite passed on each system. The separately reported Satellite Beam sound issue remains open.

These are emulator results. Native MiSTer FPGA and flash-cartridge testing of the combined kit remains open.

## Current main release audit

The audit examines the kit in the checked-out revision. The local check on 6 December 2026 used the published kit from `720e295eeab00bbfcba0b7fcd3da805880ed1cf7`, with SHA-256 `10ba1a1cd2cbd9a8828e9b02096e96266f880727172baeed3f866658e2f944cc`. The outer archive contains six files, the base stage references 19 IPS files and the final stage references 16. The two manifests have 24 unique target entries each. The archive members were independently decompressed and their ZIP CRCs checked; the top-level patcher and both XML copies matched the standalone files byte for byte. No new ROM reconstruction or runtime execution is implied by these checks.

From a clean checkout, run:

```sh
python tools/build/audit_release.py
python tools/build/audit_release.py --stock /path/to/WHP.zip
python tools/build/audit_release.py --stock /path/to/WHP.zip --bios-dir /path/to/bios
```

The first command checks the kit and manifest SHA-256 values, IPS syntax and bounds, source slices, XML identities, compact program fingerprints and documentation, then runs the ROM-free export and MAME result-parser unit tests. The second reconstructs all output formats, independently decodes them, and checks overwrite protection and rejection of a damaged stage. The third adds the MAME software audit and the existing all-scenario AES/MVS replay suite, including the [measured-frame raster coverage check](ARENA_RASTER_ASSERTIONS.md). Install MAME 0.276 and supply the matching BIOS archives (including UniBIOS 4.0 for AES). The script records the checkout SHA and individual statuses in `release-audit.json`; omitted tests are NOT_RUN, not PASS. MAME logs are stored locally under `release-audit-logs`. Original ROMs and generated ROM images must not be uploaded to CI.

The audit also checks the three public download checksums and the fingerprints for the bundled Death Match program and sound changes. The GitHub Actions workflow runs the ROM-free checks on Windows and Linux with Python 3.9 and 3.12. Linux also runs the raster, hardware-observer and Continue Lua scripts in an in-memory host. The hardware bench passed 52 synthetic MAME checks on AES and MVS. WHPR gameplay and physical cartridge checks require their own runs. [Download checksums](../patches/SHA256SUMS) · [Hardware bench](HARDWARE_BENCH.md)

Each completed MAME profile writes `scenario-results.json`, with the outcome, error and attempt count for each scenario and the two-player random draw coverage. The release audit copies these summaries alongside the logs and includes the per-profile data in `release-audit.json`. A failed scenario still fails the runtime audit.

### Published kit rerun on 13 December 2026

MAME 0.276 ran the 38 scenarios per BIOS against the preceding centered Zeus kit. AES with UniBIOS 4.0 used rebuilt source A. MVS with the Europe BIOS used rebuilt source B. The two sources produce identical game data. Both profiles passed all arena-entry and offensive trap scenarios. Failures were confined to the floor assertions listed below. All 16 decor runs had zero writes outside the floor table and zero VRAM resume-address errors.

| Profile | Scenarios passed | Floor assertions failed | Maximum measured floor displacement |
|---|---:|---|---:|
| AES | 34/38 | `17`, `18`, `19`, `1A` | 15 px |
| MVS | 32/38 | `15`, `16`, `17`, `18`, `19`, `1B` | 17 px |

### Death Match clock at round entry

The reported MiSTer symptom also appears under MAME 0.276. The original HUD first draws `200` over the white transition. It draws `199` on the arena while the referee is visible and the two fighters are still entering. The updated kit delays the first clock draw until the Death Match lettering starts, when both fighters and the arena are visible.

The frame probe in `tools/mame/round_intro.lua` captured four pairs on the water arena (`0x15`), Jungle (`0x18`) and Satellite Beam (`0x1A`). Jungle was checked with AES and MVS. The displayed `199` moved 96 frames later in each replay. All 990 paired snapshots matched outside the clock area, and the internal first decrement and the frame enabling combat matched in every replay. All four patched replays also displayed `198` on the next decrement. Physical MiSTer validation remains open.

A follow-up checked all eight Death Match arenas on each BIOS. At the first visible `199` the stage and both fighters were visible in all 16 captures. The FIX cells displayed `198` at the next internal decrement in each replay.

`round_clock_continue.lua` reuses the accelerated Continue scenario and observes the timer reset, the first visible `199` and the next tick to `198`. All four routes passed (AES/MVS, solo/versus), including both fights on either side of Continue. The versus routes each exercised an intermediate fight as well, for ten verified intros. With the preceding kit as a negative control, the MVS solo Continue route still completed, and the clock observer rejected both early draws.

To reproduce the MVS solo run from the repository root with MAME 0.276, rebuild the standard kit into `OUT` and use a new capture directory. The run is successful when both `WHPR_RESULT continue_solo PASS` and `CONTINUE_CLOCK_RESULT PASS` appear in the log. For versus, set `WHPR_HW_CASE=continue_versus`. For AES, use `aes -bios unibios40 -cart whpdm` in place of `neogeo -bios euro whpdm`.

```sh
mkdir -p work/clock-continue
DRIVE_SCRIPT="$PWD/tools/mame/round_clock_continue.lua" \
  WHPR_HW_CASE=continue_solo WHPR_HW_CAPTURE_DIR="$PWD/work/clock-continue" \
  mame neogeo -bios euro whpdm -hashpath OUT -rompath "OUT;bios" \
  -noreadconfig -noautosave -skip_gameinfo -video none -sound none -nothrottle \
  -autoboot_delay 0 -autoboot_script "$PWD/tools/mame/drive.lua" -seconds_to_run 210 \
  > work/clock-continue/run.log 2>&1
```

### Release with Death Match clock and Satellite Beam fixes

The standard IPS kit ships both changes. Source A and B reconstructed identical standard NEO and NeoSD C32 images. MAME 0.276 accepted the software sets, and all 24 ROM components and the BackBit and Darksoft exports passed identity checks.

The matched Satellite Beam replays on AES and MVS showed `199` at the Death Match lettering and updated it to `198` at the next decrement. The audio observer counted ten dispatches and ten starts each for `AA` and `A3` on both profiles. The combined changes also passed both clock checks in the MVS solo Continue route. Physical MiSTer playback remains to be verified. [Installation](../patches/README.md)

### A/B checks for future releases

When releasing a change to the game or the patcher, update the shared IPS kit and verify both source inputs. Rebuild all exports from version A (`WHP.zip`) and version B (`whp_v2.zip`) with the same options. Compare the resulting `.neo` files, XML and decompressed ZIP members. Run the MAME software-list audit on both generated `whpdm` sets and replay any affected gameplay before publishing. [Source fingerprints](../patches/README.md#supported-whp-inputs) · [MAME audit command](../README.md#mame)

## BackBit Platinum MVS

The compact build places Exploding Spike and Jungle in the same Death Match bank. Both stages share the flame reaction data and retain their own scenery, objects and trap entry points. Jungle's collision lookup checks the bounds of the five consecutive offensive frames and selects either their shared box or the empty box. The stage palette loader keeps slot `0xd7` available for the native sprite engine. The compact bank retains 352 bytes in its main data area.

| CPU region | Program offsets | Selector |
|---|---|---:|
| Fixed 68000 window | `0x000000–0x0FFFFF` | Fixed |
| Original WHP switchable window | `0x100000–0x1FFFFF` | 0 |
| Title and mode selector | `0x200000–0x2FFFFF` | 1 |
| Death Match arenas `15/1c`, `16`, `17/18`, `19/1b`, `1a` | `0x300000–0x7FFFFF` | 2–6 |

The former 9 MiB release produced nine full banks and a parsing error in NeoDecode 1.0.9a. The compact build fills the 8 MiB PROM without trimming banks. The six files in the patcher's BackBit export match the manufacturer tool's conversion of the compact NEO byte for byte. [BackBit specifications](https://store.backbit.io/product/backbit-platinum-mvs/) · [Firmware revisions](https://www.backbit.io/downloads/Firmware/PlatNeoG/Revisions.txt) · [NeoDecode source](https://github.com/evietron/BackBit-Convert/blob/d11730bcc62c7f9cfaf362726f793c6649f3d5f8/NeoGeo/Program.cs)

| Check | Result |
|---|---|
| IPS reconstruction | The extracted patcher rebuilt all 24 chips from original WHP and reproduced the compact ZIP members, XML and NEO. It generated the six verified BackBit files. |
| MAME 0.276 | The software list audit passed. Both AES and MVS matched every byte of the seven switchable 1 MiB windows and the fixed window beyond the BIOS vectors. |
| Stage routing and traps | Loaded all eight stages and exercised five offensive trap stages in AES and MVS. If a MAME session never reaches the mode selector, the compact bench retains the startup log and retries up to twice. Every assertion after the selector opens must pass on the first attempt. |
| Shared-bank rendering | 900 active frames per arena and machine for Exploding Spike and Jungle. No resumed VRAM access used the wrong address and no tile referenced a palette slot occupied by packed data. Residual raster offsets and writes past the active floor table were observed, also present in the 9 MiB baseline. |
| Normal mode | AES passed mode selection, a two-player NORMAL round through timeout, and the two-player mode selector. |

Physical BackBit testing remains open. MAME exercises AES and MVS cartridge banking, and NeoDecode verifies the BackBit file representation.

| Compact file | SHA-256 |
|---|---|
| `WHPR_IPS.zip` | `7baebba3aeb8a85c34718fc87467611433608833f35e209d3037a46bdbf33cc9` |
| `WHPR.neo` | `36dd8f6951c0624f9675b764256e33a295831492c3a8294f20637a46fc0ed2f2` |

### Reproduce the compact build and tests

Run the reproduction with the source at the first compact release (`3fba95d6aa4425f7be8846f40912f336fb76740c`). Use the original WHP and WH2 archives, the verified [9 MiB Zeus Saturn build](RELEASE_RESTORATION.md#zeus-saturn-and-mode-select-audio), GNU 68000 binutils and Capstone 5.0.7. The builder compares the source-generated DM banks with the verified 9 MiB reference before applying the compact layout.

```sh
python3 tools/build/compact_backbit.py WHP.zip wh2.zip zeus-out compact-out
mkdir -p kit
python3 tools/build/create_stock_bundle.py patches/WHPR_IPS.zip compact-out/neogeo.xml kit/WHPR_IPS.zip \
  --stock WHP.zip --target compact-out/whpdm.zip
python3 tools/build/test_backbit.py
python3 tools/mame/test_modes.py --compact-banks --stages --traps --hashpath compact-out \
  --rompath 'compact-out;bios' --system aes
python3 tools/mame/test_modes.py --compact-banks --stages --traps --hashpath compact-out \
  --rompath 'compact-out;bios' --system neogeo --bios euro
```

For the independent window audit, set `WHPR_BANK_NEO` to an absolute path to the compact NEO and run MAME with `-autoboot_script tools/mame/verify_bank_windows.lua`. For the shared-bank sprite check, set `WHPR_PACKED_PALETTES=1` when running `raster_detail.lua` on stage `17` or `18`.

## Death Match stage banking

The fixed P1 hook uses 16-bit writes to `0x2FFFF0`. It saves the 68000 status register, masks interrupts while choosing the arena and publishing the latch and `DMACT`, then restores the caller's status register before the stock stage loader. The stage chooser and its tables have identical addresses and bytes in each Death Match bank. This lets the hook run the chooser in the active bank. The first entry from selector 0 still uses selector 2 to run the chooser.

| Transition | Selector writes captured in MAME 0.276 on AES and MVS |
|---|---|
| WHP to Jungle | `2, 4` |
| Jungle to Metal Mesh | `5` |
| Metal Mesh to the other arena in the same bank | `5` |
| Death Match to a stock stage load | `0` |

Use `-autoboot_script tools/mame/verify_stage_banking.lua` and add `-autoboot_delay 0 -seconds_to_run 12`. The test isolates the stage hook and checks word writes, interrupt masking, the published RAM state, the selected stage and return through the original 68000 loader. The eight arena replays run separately and compare the selected windows with the NEO payload. All eight arenas and the five trap replays passed on each MAME profile. The change is confined to the fixed P1 hook and its call site in the preceding compact release. The program remains 8 MiB with selectors 0–6.

| Candidate file | SHA-256 |
|---|---|
| `WHPR_IPS.zip` | `fc5d0ea4283d86cff6c62da31ca2c013b9208a6dfef5901cb8b699d9a178b765` |
| `WHPR.neo` | `ccdf8dc6a7bc97bcb2646d74c0e4e70a9d3b16ebff330becd7f8e30b0eaa4642` |

See the [title-screen fix](#title-screen-fix) for the current NeoSD results.

### Compact NeoSD C32 export

The patcher selects NeoSD C32 by default in the GUI when the kit includes the C32 overlay. The command-line option `--neosd` adds the same `WHPR_NeoSD_C32.neo` export. It translates the sprite tile numbers in the selector snapshot and writers, the eight Death Match arenas and the imported sprite frames. The original C data is copied into three unused ranges below 32 MiB. The NEO header retains the 64 MiB C region and the original NGH. See the [C-ROM bench](CROM_DEATHMATCH_BENCH.md) for the alias simulation.

| File | SHA-256 |
|---|---|
| `WHPR_IPS.zip` | `a171dd10485c7cac3f2875dea62ffc825beb26fbaf8bb1f7d6c9d43884c86faf` |
| `WHPR_NeoSD_C32.neo` | `4ad0096c3bbb42fef12b506da0346d9e269035cbb5869bbb3662a4f6b39fdf09` |

The kit contains the C32 P2 overlay. The patcher verifies its digest and base P2, then recreates the sprite copies from the verified ROM components and checks the resulting NEO digest. The stock-mode MAME, BackBit and Darksoft output layouts still use the standard P2 and C data.

To regenerate the overlay and package from the corresponding standard `WHPR.neo`, install GNU 68000 binutils and run:

```sh
python3 tools/build/neosd_c32.py OUT/WHPR.neo c32-build --kit patches/WHPR_IPS.zip
```

This table identifies the first C32 kit. The [current fingerprints](#current-compact-kit) identify the latest C32 release. The [title-screen fix](#title-screen-fix) records the NeoSD title test.

### MAME cold-boot software list

The compact kit with explicit standard cartridge selection has SHA-256 `10ba1a1cd2cbd9a8828e9b02096e96266f880727172baeed3f866658e2f944cc`. It reproduces the same verified NEO hash above. Use its `neogeo.xml` with MAME 0.276. The updated patcher adds the cartridge declaration when unpacking older kits. See the [reset trace and comparison](STARTUP_LOGO_VALIDATION.md#mvs-cold-boot).

## Cross-format verification

Build the IPS kit with `--darksoft --backbit` and run `python3 tools/build/verify_exports.py OUT`. The auditor checks the 24 MAME components against the XML by size, CRC32 and SHA-1, then decodes and compares each cartridge export against those components.

| Target | Verified result |
|---|---|
| MAME | The software list audit loads the generated set. The 68000 fixed region and all seven program windows are checked on AES and MVS. |
| NeoSD Pro | The NEO header and all P, S, M, V and C data match the MAME set. The manual uses the NEO file at the root of the microSD card. [Terraonion manual](https://shop.terraonion.com/media/public/shop/products/manuals/NeoSD_PRO_AES_Manual.pdf#page=2) |
| Darksoft Multi | `prom`, `srom`, `m1rom`, `vroma0` and `crom0` decode to the same chips. All eight C pairs match ROMWak `/d` at commit `0ae15ec2`. The ASCII setting `10` uses standard P banking with all graphics address bits. [Darksoft format](https://www.arcade-projects.com/threads/how-to-convert-files-to-work-with-neogeo-multi.24393/) |
| BackBit Platinum MVS | Six files match NeoDecode 1.0.9a byte for byte. The flash cartridge capacity is 8 MiB for P ROM. [Format source](https://github.com/evietron/BackBit-Convert/tree/d11730bcc62c7f9cfaf362726f793c6649f3d5f8/NeoGeo) |

All three physical flash cartridges still require a hardware run. An independent Geolith diagnostic core also matched all seven loaded `.neo` program windows on the first compact build. The headless UniBIOS replay stopped before combat for both that build and the 9 MiB reference.

## Differential Death Match bench

Run the same input routes on MAME AES and MVS with the stock 9 MiB reference and the current 8 MiB compact set. The `--card` option adds the virtual AES memory card route through Data Save, Game Over and Best Heroes. The bench forces the selected stage after opening Mode Select and uses an injected K.O. to bound the end-of-round route.

```sh
python3 tools/mame/backbit_regression.py --reference zeus-out --compact compact-out \
  --bios-dir bios --output regression-default --jobs 4
python3 tools/mame/backbit_regression.py --reference zeus-out --compact compact-out \
  --bios-dir bios --output regression-jungle --stages 18 --delays 0 17 51 --jobs 4
python3 tools/mame/backbit_regression.py --reference zeus-out --compact compact-out \
  --bios-dir bios --output regression-card --systems aes --stages 17 18 --card
```

`results.json` records bank checks, resets and the input hashes. `captures.csv` compares the raw pixels at matched landmarks. `combat_diffs.csv` identifies the first difference in player coordinates, life, reactions or round state. Timing and visual differences remain visible even if both runs reach every landmark. Startup attempts that miss the selector are logged separately.

On Jungle, the first compact kit delayed J2's trajectory by one frame on AES and delayed the K.O. count by 577 frames on two of three MVS replays. The bounds check restored the same player and combat state trace and the same count timing on all six paired AES/MVS scenarios. Different capture hashes fell from 46 to 4 out of 120. The four remaining differences were on MVS during combat. The program change is confined to selector 4 in P2.

The raster bench still reports intermittent position errors on the ring floor. With the first compact kit, the MVS movement-and-jump route of Exploding Spike reduced the maximum from 90 to 15 pixels while increasing writes outside the expected 80-word floor table from 21 to 563. This is a timing issue to keep under observation. The paired bank checks and export tests cover the data path independently.

### Final compact ROM replays

| Check | Result with the kit above |
|---|---|
| Death Match | Eight arena loads and five trap scenarios passed on each of AES and MVS. Both players' streak update and the two-player Death Match selector passed on AES. |
| Full round | The differential arena matrix completed on both profiles. One MVS Jungle session terminated before the selector with MAME's `IN5` input mapping error. A separate replay completed the round with identical combat traces. |
| Save and return | Both shared-bank stages reached Data Save, Game Over and Best Heroes on AES with a test memory card. The normal two-player round passed through timeout. |
| Menu sound | One sound per cursor change was observed at the 68000, Z80 and SSG on AES and MVS. Three moves and one confirmation were checked per player. |
| Soft reset | All six replays passed on AES and MVS. Reset from the title, a naturally selected Death Match arena and Jungle in bank 4 restored bank 0 and reached 240 active frames of NORMAL with no stale title sprites. |

Use the [reset replay](FULL_TITLE_AES_MVS_2026-11-29.md#reboots) with `RESET_AT=fight WHPR_REBOOT_STAGE=18` to deliberately reset during Jungle. Set the AES BIOS to `unibios40` to reproduce this run and use `euro` for MVS.

## Sprite and collision checks at round transitions

The differential bench samples the first 24 frames after each observed phase change, then every eighth frame. `sprites.tsv` records the SCB3 sprite-list demand and largest SCB1 tile ID per phase. `sprite_diffs.csv` puts the two versions side by side. The sprite-list demand is calculated from VBL snapshots, including chained columns and sprites whose X is off screen. It is an estimate of pressure on MAME's 96-entry scanline list. [MAME 0.276 sprite generator](https://github.com/mamedev/mame/blob/mame0276/src/mame/neogeo/neogeo_spr.cpp)

The eight arenas passed all 32 AES/MVS replays across the reference and compact builds. Each build contributed 5,671 sampled frames. No sampled sprite addressed beyond the 64 MiB C region. The tracked combat state matched in all 16 pairs. The two differing captures out of 320 were in combat, one on Exploding Spike and one on Jungle. The sampled intro, count, result and bonus captures matched.

| Intro with sprite demand over 96 | Peak on both builds | Sampled frames over 96 on each build |
|---|---:|---:|
| AES `0x15` | 101 | 1 |
| AES `0x19` | 103 | 8 |
| AES `0x1b` | 97 | 1 |
| MVS `0x19` | 97 | 3 |

The round matrix found no overflow at the count, result or bonus landmarks. The shared-bank save replays also matched the reference, with peaks of 37 sprites per line at Data Save and 46 at Game Over and Best Heroes. A separate close-range MVS replay of Exploding Spike requested as many as 126 sprites on one line on both builds. A sprite can be omitted from that line when the list is full. This graphics limit is independent of the hitbox engine.

The five trap stages produced 51 traced events across AES and MVS. The trap assertions check life transfer and reaction states for the attacks and ground/air cases reached by the replays. The NORMAL two-player test also checked an actual hit, timeout and loser selection. Its intro and result peaked at 72 and 60 sprites per line on AES and 79 and 69 on MVS. Set `WHPR_SPRITES_OUT` to an existing output directory and `WHPR_SPRITES_SCRIPT` to the absolute path of `tools/mame/sprite_transitions.lua` to enable that recording for `test_modes.py --case normal_match`.

These tests cover the recorded input routes. An exhaustive matrix of all character, move, block, throw and airborne pairings remains open.

### Roster contact replays

The `contact` style in `frame_probe.lua` approaches a defender with A/B/C/D inputs and cycles through neutral, crouching guard, jumps by the defender and jumps by the attacker. The fixture selects each of the 19 attacker IDs and uses Hanzou as defender, with Muscle Power as defender when Hanzou attacks. It forces the arena before the round. Player positions, life and stun during combat come from normal game execution.

| Profile | Matched reference and compact routes | Frame records per build | Damage records including traps | Routes with a guard flag |
|---|---:|---:|---:|---:|
| AES, P1 attacks on Jungle `0x18` | 19/19 | 10,906 | 72 | 13 |
| MVS, P2 attacks on Exploding Spike `0x17` | 19/19 | 10,906 | 133 | 19 |

All 38 paired `frames.csv` files and the ordered damage events match the 9 MiB reference. The 205 logged events include 167 with fighter attack IDs. Each route recorded at least one such event. Nine starts on MVS were replayed with a shifted opening input schedule before the fight. The selection, mode and expected stage window were confirmed before accepting those traces. This checks both player positions across the recorded routes, with complete attacker coverage against the selected defenders. The full roster-by-roster contact matrix remains open; the separate [pair-entry matrix](PAIRWISE_COMBAT_MATRIX_2026-12-20.md) checks native selection and 180 stable combat frames without exercising every attack pairing.

For example, set `WHPR_STYLE=contact WHPR_MODE=dm WHPR_FRAMES=575 WHPR_CHAR=18 WHPR_TARGET=2 WHPR_SIDE=2 STAGE=17` and `OUT` to a new directory. Launch `drive.lua` with `DRIVE_SCRIPT` pointing to `tools/mame/frame_probe.lua`. Require `FIGHT_WINDOW mode=1 stage=17 bank=4` and 574 rows after the CSV header. On AES use `WHPR_SIDE=1 STAGE=18`, which loads bank 5 on the reference and bank 4 on the compact build.

### Son Gokuu throw and Hanzou projectile

`test_contacts.py` runs five controller replays per system against both builds. Son Gokuu faces Hanzou in neutral and crouching guard. Hanzou fires at Muscle Power in neutral, crouching guard and while Muscle Power holds back to retreat. The fixture selects fighters and arena. All contacts and results come from execution of the game.

| Deathmatch profile | Matching pairs | Throw finishes in neutral / guard | Projectile hits in neutral / crouching guard / retreat |
|---|---:|---:|---:|
| AES, P1 on Jungle `0x18` | 5/5 | 1 / 2 | 5 / 5 / 6 |
| MVS, P2 on Exploding Spike `0x17` | 5/5 | 2 / 2 | 9 / 9 / 9 |

Across 7,190 combat frames, 73 contact records and 61 damage records per build, all traces match after aligning fight starts and mapping the two relocated Deathmatch trap handlers. The throw check pairs attack `094d` with its player-source write at `04bc18` and verifies the defender's input, held reaction `fa` and subsequent state `aa`. In the guard replays, the first throw removed 22 life on both systems. An additional compact control built by restoring the original bytes at both offsets in `tools/build/apply_gokuu.py` block-flagged all five observed throw finishes, each for 1 life, and transitioned to `3c`. The control confirms the guard fix is active and survives compact banking.

Hanzou's attack `00d6` reaches the defender through `04dcbc` from the projectile handler `04e15a`. In all guard and retreat hits it cost 1 life. Players were up to 119.16 px apart at impact, with the projectile itself 16.56 to 23.59 px from the defender. In a separate solo AES Jungle replay of the compact kit, the previously investigated `05cb` and `05cc` codes also came through `04dcbc`, using object handler `0546b0`. One `05cb` hit occurred with players 100.04 px apart and the object 29.66 px from the target. Rectangle overlap and matched-build replays of those two attack codes remain open.

Run with MAME 0.276 and the BIOS sets used above.

```sh
python tools/mame/test_contacts.py --reference reference-mame --compact compact-mame \
  --bios-dir bios --output contact-replays
```

Both input folders contain `whpdm.zip` and the matching `neogeo.xml`. For the optional negative control, restore the original CPU-order bytes in P1, retaining its word-swapped MAME encoding. Update the P1 CRC and SHA-1 in the control's XML and pass its folder with `--guard-control`.

### Live scanline lists

`verify_live_sprite_list.lua` reads the actual alternating SCB3 lists at `0x8600` and `0x8680` after MAME builds the list for each line. It compares all admitted entries with the eligible SCB3 slots in order. Lines where the live list and current slot state disagree are excluded from the count. The probe preserves the close-range input sequence used by `fine_visual.lua`.

On MVS Exploding Spike, all 10,752 sampled lines aligned on each build. Both produced identical traces with 3,028 full lists and extra eligible sprites, including 1,808 lines with an omitted slot in the `100–244` band. At frame 3103, line 176, 126 slots were eligible. The first 96 were present in the live list and the remaining 30 were absent. This confirms real list truncation in MAME. It does not establish that each omitted sprite contributed a visible pixel or that each slot in the tracked band belonged to a fighter.

To reproduce, use the MVS European BIOS and set `S=17 STYLE=0 N=1000 WHPR_BEAM_FIRST=3090 WHPR_BEAM_FRAMES=48`. Set `DRIVE_SCRIPT` to `tools/mame/verify_live_sprite_list.lua`, `WHPR_FINE_SCRIPT` to `tools/mame/fine_visual.lua` and `OUT` to a new directory. Run `drive.lua` as the MAME autoboot script. Compare `live_sprite_list.tsv` and the `LIVE_SPRITES` summary between builds.

## Repacked Zeus Saturn kit

The patch directory contains the ZIP, the standalone patcher, the MAME XML and the installation README. The standalone patcher and XML match the copies in the bundle. The base and final archives match the SHA-256 values in `release.json`. All 19 base IPS files and 16 final IPS files match their declared sizes.

The extracted patcher rebuilt all 24 ROM components from stock WHP and generated the same XML and NEO as the Zeus Saturn release. MAME 0.276 accepted the generated software set. The test also verified rejection of a mismatched bundled XML, protection of existing output files, and compatibility with the earlier NeoSD playtest kit. [Checksums](RELEASE_RESTORATION.md#zeus-saturn-and-mode-select-audio).

## Zeus Saturn kit verification

| Check | Result |
|---|---|
| Patch folder | One IPS ZIP, one standalone patcher, one MAME XML and the installation README. |
| Internal stages | The 19 base IPS files and 16 final IPS files are present. Both stage hashes match the manifest. |
| Published copies | The standalone patcher and XML match the copies in the kit. The two internal XML copies match each other. |
| Stock reconstruction | The extracted patcher reconstructed 24 components. Its XML and NEO match the tested release. |
| MAME software audit | MAME 0.276 accepted `neogeo:whpdm` from the generated ZIP and XML. |

The CLI checks used the stock `WHP.zip` and Linux. [Current checksums](RELEASE_RESTORATION.md#zeus-saturn-and-mode-select-audio).

## SCB1 v2 kit verification

| Check | Result |
|---|---|
| Kit contents | Both IPS stages, the release manifest, the patcher, the MAME XML and the installation instructions are present. The staged IPS sizes and SHA-256 values match their manifests. |
| Stock ROM, command line | `WHPR_Patcher.py --apply` reconstructed all 24 ROM members from original `WHP.zip`. Each member matched the tested SCB1 v2 build. The generated NEO and XML matched byte for byte. |
| Stock ROM, graphical interface | In Tk on Linux with a virtual display, **PATCH & VERIFY ROM** reported PASS. The same 24 MAME components, matching XML and verified NEO appeared in `OUT`. |
| Output protection | A second application left the three existing outputs intact. A modified second IPS archive failed the integrity check and produced no ROM files. |
| MAME software audit | MAME 0.276 accepted the newly generated software set. |
| Historical compatibility | The updated patcher applied the earlier title-reveal ZIP and reproduced its recorded NEO SHA-256. |

The kit's patcher and software list match the separate copies in `patches/`. The directory contains the ZIP, one patcher, the MAME XML and its README. See the [SCB1 v2 checksums and test scope](RELEASE_RESTORATION.md#scb1-v2-raster-release).

## Title-reveal kit verification

The published kit at `f15ae0d` passed these checks on 30 November 2026.

| Check | Result |
|---|---|
| ZIP integrity and manifests | Both internal stage hashes match `release.json`. All 19 base IPS files and 16 final IPS files are present and match the sizes declared in their manifests. |
| Published copies | The standalone patcher matches the copy in the kit byte for byte. The standalone MAME XML matches both the top-level kit XML and the copy in `final.zip`. |
| Stock-ROM reconstruction | The extracted patcher installed from the original `WHP.zip` on Linux. All 24 output ROM members and the generated XML and NEO match the MAME-qualified build byte for byte. |
| MAME software audit | MAME 0.276 reports `romset neogeo:whpdm is good` for the newly generated files. |
| Existing output | A second application is rejected and all three existing files retain their SHA-256. |
| Damaged stage | A modified `final.zip` fails the bundle integrity check before any ROM output is written. |

GUI and CLI call the same patch function. The checks above used the Linux CLI. See the [title-reveal release tests](RELEASE_RESTORATION.md#title-reveal-release) for AES and MVS runtime coverage.

## Initial stock-ROM patcher tests

The initial patcher used two stages and wrote `whpdm.zip`, `neogeo.xml` and `WHPR.neo` to `OUT`. Its 29-byte P1 update and eight-byte P2 SELECT correction reproduced the build distributed at that time. The 24 ROMs and NEO matched byte for byte. The NEO manufacturer field starts at offset 77.

The first Linux run passed 11 tests with a fixture and simulated permission denial. The source archive was unavailable for that run.

## Follow-up stock-ROM verification

A later Linux run used the original `WHP.zip` with SHA-256 `31bb8485e4827cfb2f8cef37408fb2ddfa81e3241d30358020affa3be0d419d2` and launched the patcher from a different working directory. All 24 intermediate and 24 final components passed verification. The generated NEO SHA-256 for that earlier build was `d652bf829dcc2e1f0be6058e6b36df7b5b6d355cd210e8d5d3d218683c448514`. MAME 0.276 accepted the software set. Native Windows UAC testing remains open.

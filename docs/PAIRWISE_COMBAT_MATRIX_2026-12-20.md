# Ordered fighter-pair combat matrix

`tools/mame/test_pairwise_fights.py` drives native two-player selection for
ordered character IDs 1–19 in both Normal Game and Death Match. The strict
platform-complete grid is **19 × 19 × 2 modes × 2 platforms = 1,444 cells**.
The first balanced pass assigns one AES or MVS profile to each ordered
pair/mode (722 cells); a complementary pass uses the opposite profile (722
cells). Because both `(A,B)` and `(B,A)` are included, every fighter occupies
both player sides on both platforms. The grid includes the Zeus (17/17),
NEO-DIO (18/18) and Son Gokuu (19/19) mirrors on both platforms and modes.
Eight additional final-candidate pilot cells cover Zeus and NEO-DIO mirrors.

The probe enters the menus with controller inputs, substitutes only the two
character IDs at the native character-write instructions, then requires 180
uninterrupted active combat frames. It writes no combat position, health,
timer, result or winner. Death Match uses the non-trap `0x1C` arena. It does
not exercise natural attacks, outcomes, consecutive matches, trap KOs,
endings or hardware cartridges; separate benches cover those paths.
In the sampled Normal two-player routes, AES selected stage `0x00` and MVS
selected stage `0x04`; this grid is pair coverage on those stages, not an
every-stage combat matrix.

## Evidence contract

The host copies the selected ROM, software-list XML and BIOS ZIPs into a
closed MAME path. It checks every XML member against its CRC and SHA-1, pins
P1/P2 SHA-1 and records SHA-256 for the staged assets, MAME and probe sources.
Every successful combat attempt records native ID selection, actual
IDs/mode/stage/bank/side at fight entry, the 180-frame gate, a MAME log and
the read-only hardware trace. Pre-selection startup failures retain the MAME
log and incomplete trace without those combat markers.
A combat attempt marked PASS must have complete native CPU-exception
observation from probe registration, zero observed CPU exceptions, resets and
sampled fixed/banked ROM mismatches. Missing markers, changed evidence, probe
errors and incomplete traces cannot pass that attempt. A pre-selection `IN5`
failure remains red with its incomplete trace; its pair-entry cell is
qualified only after two isolated, unchanged-input PASS replays.

For the exploratory Normal sweep, the MAME path was a shell launcher (SHA-256
`080355f653f94f3a597a8872d79b68ca99333ed63b38982be03c3a36213f69dc`).
Its actual 0.276 ELF has SHA-256
`b2dc14200a8318a5e123ad58491e68a4473fd14cfafd2e075c40600ad38cdf86`.
The host source at sweep start is preserved as
`work/pairwise/full361-normal/runner_at_start.py` (SHA-256
`64ea7031a62af233e8aef261c7f1004b393d56e698be80aea9263f9e146586ce`).
`runtime-identity.json` in that evidence directory records both executable
hashes separately. The current runner pins the launcher and inner ELF hashes
and metadata in its manifest, checks file identity around every cell, and
rehashes both after the grid.

The raw hardware observer marks the current program **FAIL** because its
existing startup executes two byte writes to mirrored bank register
`0x2FFFFE` from PC `0x1C0E4`. The pairwise verdict tolerates **only** the exact
pre-fight signature: two `BANK_BYTE` and two `BANK_PORT_ALIAS` events, value
zero, high-byte mask, phase zero, before fight entry. It retains the raw
hardware failure and event details in each case. A different count, address,
PC, phase or any additional hardware violation fails the pairwise case.
The traces also record `PALETTE_ACTIVE_ACCESS` as a **REVIEW** indicator,
typically 4,680–4,707 events per completed first-attempt combat trace. It is
not established as a physical defect and is not included in the bank-write
allowlist. The final JSON retains its counts separately from the bank
violations; pairwise PASS does not make the REVIEW indicator disappear.
The earlier `OUT_PaletteE` kit (ZIP SHA-256
`5c159a61a420fe8aff748f1982e47ab0f1267fbc901728b1ade5a22724acadb3`)
already produced the same two events in the MVS Continue trace at frames
543–544 (`work/visual_candidate/continue-bench/neogeo-euro-continue_solo-01/trace.jsonl`).
That earlier kit and the pilot candidate below have identical P1 SHA-1.
Against the OilGuard kit, that pilot changed only six P2 bytes in the Death
Match bank-4 campaign hook, far from the startup PC. The frozen scratch
candidate below has a later P1 change, and its own traces still record the
same two startup writes. This is an inherited open defect, not evidence of a
pairwise regression.

## Candidate pilots

Candidate P1 SHA-1 `7254d41c9351beabc21aaf56396b4f44b29f0cd3`, P2
SHA-1 `d242ef038acb29d8e8612ccccdeb686529bf95e2`, MAME 0.276:

| Cells | Scope | Pairwise result | Raw hardware contract |
| --- | --- | --- | --- |
| 4 | Son Gokuu 19/19, AES/MVS, Normal/DM | 4 PASS | 4 FAIL: inherited bank mirror writes |
| 8 | Zeus/Son Gokuu both orders and mirrors, AES Normal/MVS DM | 8 PASS | 8 FAIL: inherited bank mirror writes |

All 12 cells had 180 consecutive combat frames, no native CPU exception,
reset or sampled ROM-window mismatch. Pilot data is under
`work/pairwise/pilot-bossmirror2` and `work/pairwise/pilot-boss-pairs`.
The initial `work/pairwise/pilot-bossmirror` pilot is retained with 4/4 red
host verdicts from requiring a raw hardware-contract PASS; its logs established
the inherited bank-register signature before the narrowly scoped rule above.
An exploratory Normal sweep on the Zeus RTS scratch P1 completed 107/107
cells before it was stopped. Two later sessions have logs but no verdict and
are explicitly incomplete. The ending-helper candidate then changed P1;
those 107 cells cannot qualify the final fixed window by byte identity.
The complete 1,444-cell run and explicit boss-mirror checks required a frozen
final scratch candidate.

## Frozen scratch candidate

`work/boss-dispatch/jack_camera_helper/whpdm.zip` has SHA-256
`db163b2120a96a933d89f435c3906e295c102e2a592f324a0058c2de83743ee5`,
P1 SHA-1 `c883ff8a8e0a0e1b09b658ebcc1339e668376731` and P2 SHA-1
`d242ef038acb29d8e8612ccccdeb686529bf95e2`. Source-delta A/B byte
reconstruction qualified the 24 chips. On these exact bytes, all eight
explicit Zeus 17/17 and NEO-DIO 18/18 mirror cells passed AES/MVS Normal/DM.
Their raw hardware reports still show the inherited `0x2FFFFE` startup
failure and palette REVIEW events. `--resume` revalidated the four Zeus logs
and traces without a MAME relaunch. Evidence: `work/pairwise/final-mirror17`
and `work/pairwise/final-mirror18`. The strict grid also includes Zeus 17/17,
NEO-DIO 18/18 and Son Gokuu 19/19 on both platforms and modes; all twelve
mirror cells passed on first launch.

## Strict matrix result

The independent saved-log audit reports
**1,444/1,444 pair-entry cells qualified**, with **1,441 first-attempt PASS**
and three MAME `IN5` failures before fighter selection. The two balanced
grids also have a separate 722-cell audit at
`work/pairwise/audit-balanced722.json`.

| Grid | First-attempt PASS | Pre-selection `IN5` |
| --- | ---: | ---: |
| Normal, balanced AES/MVS | 361/361 | 0 |
| Death Match, balanced AES/MVS | 360/361 | 1 |
| Normal, complementary AES/MVS | 359/361 | 2 |
| Death Match, complementary AES/MVS | 361/361 | 0 |

The three original failures were MVS J1 ID 7/J2 ID 17 in Death Match,
MVS J1 ID 15/J2 ID 1 in Normal, and MVS mirror ID 16/16 in Normal. All
three original red cases remain in their grids. Seven isolated replays used
unchanged ROM, BIOS, MAME and probe inputs: six passed the 180-frame gate and
one again hit `IN5` before selection (the ID 7/17 case). Each original red
key has two distinct PASS replay sessions. This qualifies the combat entry
route; it does not erase the MAME startup failures or qualify startup
reliability. The auditor rehashes the staged assets of every replay as well
as the original grids.

The first-attempt stage counts are 1,441; the three pre-selection failures
have no stage. Successful Normal routes selected AES stage `0x00` (361) and
MVS stage `0x04` (359); successful Death Match routes selected stage `0x1C`
on AES (361) and MVS (360). All completed combat traces passed the CPU
exception, reset and sampled ROM-window checks. The raw hardware verdict
remains **FAIL** for the inherited `0x2FFFFE` writes; first-attempt PASS
traces also contain 6,761,860 palette REVIEW events in aggregate.

The compact aggregate [pairwise combat evidence](evidence/pairwise-combat-matrix-2026-12-20.json)
contains all 1,444 distinct `(mode, J1, J2, profile)` keys, first-attempt
status and qualification, seven replay records, SHA-256 log/trace/manifest
hashes, ROM/BIOS/MAME pins and the raw hardware findings. Detailed logs and
traces remain under `work/pairwise/`. The JSON contains no ROM or image bytes.

The final runs supplied `--rom`, `--bios-dir`, `--mame`, `--output`,
`--expect-p1-sha1` and `--expect-p2-sha1` for the frozen scratch candidate.
Their source snapshots are preserved in each evidence directory; the tracked
runner's default P1/P2 pins were updated to those same final hashes afterward.
The tracked runner now supports `--invert-balanced` and matches the saved
complementary runner and its eleven pinned source files byte for byte.
`--resume` rechecks the source and asset manifest and each completed log and
trace before skipping a cell. It rejects a changed probe or launcher. The
current runner also rejects a changed inner MAME ELF.

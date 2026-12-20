# Campaign and ending matrix — 2026-12-20

## Test contract

`tools/mame/normal_campaign.lua` selects a fighter through the native roster, chooses Normal Game, and follows ten regular opponents, Zeus and NEO-DIO. It checks every round entry and win, then observes the final ending, credits interval, Game Over and title return. It advances each KO by writing the opponent's life sentinel after 120 live frames. This verifies progression and playback, **not natural combat**. `tools/mame/campaign_matrix.lua` follows the corresponding 12-win Death Match ladder and observes the post-final route.

`tools/mame/test_normal_campaign.py` and `tools/mame/test_campaign_matrix.py` pin the actual MAME software set: ROM ZIP/contents, XML, BIOS ZIPs, MAME executable, driver and Lua observer. They derive `-hashpath` and `-rompath` from the verified directories. MAME 0.276 runs with `-debug -debugger none` and native 68000 exceptionpoints; a missing observer, CPU exception, reset, invalid result, timeout or wrong route fails the cell. The Normal runner uses Pillow to validate captured PNGs. Silent/headless video runs do not establish music or audio quality. The runners store a manifest, per-cell log, result and PNG fingerprints. `--resume` reuses only a completed cell whose manifest, log and screenshots still match.

The [hardware observer controls](HARDWARE_BENCH.md#exceptions-that-do-not-visibly-stop-the-game) positive-test native vectors 3–11; vector 2 bus error remains unexercised. A CPU exception count of zero in this campaign has that sensor scope.

The completed Normal-grid manifest hashes the MAME launcher script (`080355f653f94f3a597a8872d79b68ca99333ed63b38982be03c3a36213f69dc`). A read-only post-hoc hash of the ELF it launches, `work/mame-0.276/root/usr/games/mame`, is `b2dc14200a8318a5e123ad58491e68a4473fd14cfafd2e075c40600ad38cdf86`. The DM runner pins both before launch.

The candidate used below is `work/campaign_reset/candidate/whpdm.zip`: ZIP SHA-256 `f35422ec368264dd5d56ee8c0affd1a6531c13d3c6cb1d12b789e60d909d920b`, P1 SHA-1 `7254d41c9351beabc21aaf56396b4f44b29f0cd3`, P2 SHA-1 `d242ef038acb29d8e8612ccccdeb686529bf95e2`. This is a scratch candidate while release regression is in progress. The earlier Normal Hanzou pilots used `work/release-prep/qa_A/OUT/whpdm.zip`, ZIP SHA-256 `7d42838ccca0e4aa8eae13090bb42e44bc122bb4c8596d9785ce7b6498cf4893`.

## Observed cells

| Profile / mode / fighter | Route and CPU | Ending evidence | Status |
|---|---|---|---|
| AES Normal Hanzou (ID 2), earlier kit | 23/23 round wins, ten regular opponents, Zeus, NEO-DIO; no reset observed | Ending text, staff credits and Game Over manually inspected; state 7 → 5 → 15 → 0 | Progression and visible ending observed; native exception observer was not installed in this initial pilot |
| MVS Normal Hanzou (ID 2), earlier kit | 23/23 wins, ten regular opponents, Zeus, NEO-DIO; native CPU exceptions 0 | Ending text, staff credits, ADK card and Game Over manually inspected; state 7 lasted 9,375 frames, state 5 lasted 790, then state 15 and title | PASS for accelerated route and visible ending |
| AES Death Match Hanzou (ID 2), candidate | 12/12 wins; Jungle stage `0x17` at win 10 progressed to the next arena; native CPU exceptions 0 | Native state 7 at PC `0x011F88`, streak RAM `0x10E216 = 12`, stage `0x1F`; ending text and credits appear but colored diagonal shards persist at left during credits; later ADK card is absent | Ending visual defect; full ending unqualified |
| AES Normal Zeus (ID 17), candidate | 23/23 wins; exact native substitution index 4 → opponent ID 7 at stage `0x0A`, then NEO-DIO twice; native CPU exceptions 0 | State 7 persists for 13,545 observed frames after the final result; no ending panel, credits or Game Over. Two late captures show the arena still displayed. | FAIL: ending progression stalls |
| AES Normal NEO-DIO (ID 18), candidate | 23/23 wins; stage `0x0A` Zeus, then stage `0x0B` NEO-DIO mirror twice; native CPU exceptions 0 | NEO-DIO ending portrait/text, staff credits and ADK card manually inspected; state 7 → 5 → 15 → title | PASS for accelerated route and visible ending |
| AES Normal Son Gokuu (ID 19), candidate | 23/23 wins, Zeus then NEO-DIO; native CPU exceptions 0 | Son Gokuu ending art/dialogue, staff credits, ADK logo and Game Over manually inspected; state 7 lasted 10,238 frames, then state 5 → 15 → title | PASS for accelerated route and visible ending |

The Death Match final win was frame 33,303. State 7 started at frame 33,735 in bank 2; state 5 began at frame 43,186 in bank 2; state 15 at frame 43,975 in bank 2; title state 0/bank 0 began at frame 43,977. The visible shard is absent from the clean Normal Hanzou credits. Static ending dispatch and the timing of the bank 0 switch need review before a Death Match ending can pass.

The Zeus pilot's stage `0x0A` opponent ID 7 follows the native fixed P1 substitution table at `0x1118E`: when selected Zeus would meet himself, it uses `[6, 2, 2, 7, 7, 6, 11, 7]` indexed by `RAM[0x10B05D] & 7`. The replay measured index 4 and asserted the resulting ID 7. NEO-DIO has no such substitution; its mirror in the final arena is native. Zeus's 23rd result occurred at frame 33,691; state 7 began at frame 34,148 and remained there until the strict 14,000-frame post-result limit. The emulator kept animating the arena, but the ending controller did not progress.

## Isolated Zeus fallback

The scratch kit `work/boss-dispatch/zeus-rts/whpdm.zip` (SHA-256 `5d196e5f94e1b5c132947648e1c79ef15a09942c2c72578926417233e8249d92`) replaces CPU instruction word `0x2011C` from JSR (`4EB9`) to RTS (`4E75`). Only the byte at CPU address `0x2011D` changes in P1. This bypasses Zeus's original debug-like ending loop and enters the common credits path. P2 is the same as the candidate above. The change is **not part of the production kit** in this report and does not create a Zeus-specific narrative ending.

| Profile | Result | Visual observation |
|---|---|---|
| AES selected Zeus | 23/23 wins, native CPU exceptions 0; state 7 credits for 8,046 frames, state 5 Game Over for 790 frames, state 15 and title return; PASS for accelerated route | Clean staff credits by +480 and +5000, clean Game Over; no Zeus-specific ending panel |
| MVS selected Zeus | 23/23 wins, native substitution index 7 → ID 7, native CPU exceptions 0; state 7 credits for 8,046 frames, state 5 for 790, then state 15 and title; PASS for accelerated route | Clean staff credits and Game Over manually inspected; no Zeus-specific ending panel |

Zeus's common credits are shorter than Hanzou's ending. The harness therefore requires the +8,500 screenshot only if state 7 lasts that long; it still requires +120, +480, +5000, Game Over and title captures and an ordered state sequence.

The pinned full-grid run on this scratch kit completed **38/38 PASS: all 19 selectable fighters on both AES and MVS**, each with 23 round wins, ten distinct regular opponents, ordered state 7 ending → state 5 Game Over → state 15 → title, and zero native 68000 exceptions. AES and MVS state 7 intervals matched per fighter, ranging from 8,046 frames for Zeus to 11,863 frames for ID 12; Game Over was 790 frames in every cell. Each cell has its own full MAME log, JSON result and seven or eight PNG captures under `work/ending_matrix/full-normal-zeus-rts/`; `normal-campaign-results.json` reports `PASS` for the whole grid. Two MAME workers took an aggregate 2,894.6 worker-seconds across the 38 cells (63.2–108.8 seconds per cell), so the elapsed host time was lower.

I manually reviewed the +480 ending and +5,000 credit capture for all 38 Normal cells. The credits were legible with no persistent Death Match left-edge shard. Boss selections ID 18 and 19 displayed their character scenes. Selected Zeus ID 17 displayed common credits, as designed by the scratch fallback, without a Zeus-specific narrative panel. ID 7 at +480 showed a solid blue transitional panel and ID 13 a black panel while their text was still typing on both AES and MVS. Separate AES follow-ups at +800, +1200, +1600 and +2000 showed ID 7's fully drawn office scene and ID 13's family scene; both reruns again completed 23/23, state 7 → 5 → 15 → title, native exceptions 0. Captures are under `work/ending_matrix/normal-followup-aes-7-13/`. A captured frame is one point in an animation, so this review does not certify every frame or subjective visual quality.

| Selected ID | AES Normal | MVS Normal | Ending interval, frames | Visual checkpoint |
|---:|:---:|:---:|---:|---|
| 1 | PASS | PASS | 9,909 | scene/dialogue at +480 |
| 2 | PASS | PASS | 9,375 | scene/dialogue at +480 |
| 3 | PASS | PASS | 9,777 | scene/dialogue at +480 |
| 4 | PASS | PASS | 10,167 | scene/dialogue at +480 |
| 5 | PASS | PASS | 10,392 | scene/dialogue at +480 |
| 6 | PASS | PASS | 10,463 | scene/dialogue at +480 |
| 7 | PASS | PASS | 10,193 | office scene at +800 |
| 8 | PASS | PASS | 9,565 | scene/dialogue at +480 |
| 9 | PASS | PASS | 11,348 | scene/dialogue at +480 |
| 10 | PASS | PASS | 10,474 | scene/dialogue at +480 |
| 11 | PASS | PASS | 10,086 | scene/dialogue at +480 |
| 12 | PASS | PASS | 11,863 | scene/dialogue at +480 |
| 13 | PASS | PASS | 10,017 | family scene at +800 |
| 14 | PASS | PASS | 9,449 | scene/dialogue at +480 |
| 15 | PASS | PASS | 9,557 | scene/dialogue at +480 |
| 16 | PASS | PASS | 10,396 | scene/dialogue at +480 |
| 17 | PASS | PASS | 8,046 | common credits only |
| 18 | PASS | PASS | 9,546 | scene/dialogue at +480 |
| 19 | PASS | PASS | 10,238 | scene/dialogue at +480 |

## Combined Death Match handoff candidate

The scratch kit `work/campaign_reset/ending_combo/whpdm.zip` (SHA-256 `b157d2c1f72ec32039a698e64fd1383736a1e5610a50a01745b85921dacbeb21`, P1 SHA-1 `34056f2853df834d4af72aec0ec82d729c5b3873`, P2 SHA-1 `038eca6deb5d8039efd5fc97d9d9906c067d22c7`) combines the Zeus fallback with a guarded VBlank return to bank 0 on the final Death Match win. This is still a scratch kit, pending source/IRQ qualification and the full matrix.

First 12-win Hanzou pilots on AES and MVS both passed the native route and exception observer. At the final state 7 transition, the next frame's AES bank 0 write at PC `0x0091EA` preceded the stage `0x1F` write at PC `0x021780`. Ending credits lasted 9,367 frames, Game Over 787, then state 15 and title; no CPU exception was reported. AES and MVS screenshots at `ending-5000.png`, `ending-8500.png` and `game-over-120.png` under `work/ending_matrix/dm-ending-combo-id2/` were manually inspected: clean staff credits, ADK card and Game Over, with the old left-edge shard absent.

An independent AES/MVS Hanzou rerun under `work/ending_matrix/dm-ending-combo-id2-mapped-fixed/` passed a stricter oracle. At the **first** stage `0x1F` write, it required native PC `0x021780`, state 7, streak 12, RAM bank selector 0, and CPU-mapped program words `002f:f130:002f:f14c` at `$2F7A40..47`. The words derive from the pinned P1 bank-0 ROM and differ from every Death Match bank. This actual mapped-memory proof is useful on MVS, where the canonical `$2FFFF0` write tap did not fire even though the handoff succeeded. Both cells completed 12/12 wins, credits, Game Over and title with zero native exceptions. However, the extra VBlank instructions in this scratch build regressed a separate Jungle MVS Turbo timing test, so this is not the final candidate.

## Synchronous ending helper candidate

The newer isolated scratch kit `work/boss-dispatch/ending-helper/whpdm.zip` (ZIP SHA-256 `924a3d5160a625557ecf0c7b0f46892301749e78f6a4675d8d4581ef4ea4ee6a`, P1 SHA-1 `1f924bc1402e95876c2e563621180eea3f15f7a4`, P2 SHA-1 `d242ef038acb29d8e8612ccccdeb686529bf95e2`) moves the bank-0 handoff to a fixed-P1 helper on the final ending path. The hot Death Match VBlank remains on the prior P2 candidate. Separate MVS Turbo Jungle replays at alternate starts 2,280 and 2,360 passed the established 8-pixel bound with baseline-identical timing and screenshot hashes, as reported by the raster owner.

A read-only AES Hanzou breakpoint at fixed P1 `$108F4` recorded `A6=$108000`, active Death Match selector `$105F02=2`, `RASOK=$FF`, state 7/stage `$15` and streak 12 at hook entry (the debugger's PC expression reported the post-fetch `$108F6`). In the same frame the bank exit cleared RASOK at PC `$2F9B98` after selecting bank 0; the native `$2FFFF0` write at PC `$0091EA` followed. The next frame's native stage `$1F` write at PC `$021780` saw `A6=$108000`, selector 0 and the actual mapped bank-0 ROM signature. This extra probe also completed the strict 12-win route with zero CPU exceptions; log: `work/ending_matrix/handoff-helper-hook-aes2/mame.log`.

Pinned strict AES/MVS Hanzou pilots at `work/ending_matrix/dm-ending-helper-id2/` both **PASS**: 12/12 wins, first stage `0x1F` write from native PC `0x021780` while state 7/streak 12/selector 0 and mapped program words `002f:f130:002f:f14c`, ordered ending → Game Over → title, native exceptions 0. I manually inspected `ending-480.png`, `ending-5000.png`, `ending-8500.png`, and `game-over-120.png` for both profiles: Hanzou's scene, legible staff credits, ADK card and Game Over rendered cleanly, with the old shard absent. The subsequent full grid on this **earlier helper kit** completed 36/38 PASS; Jack failed on both profiles, as documented below.

For each BIOS profile, the helper Hanzou `ending-8500.png` ADK card and `game-over-120.png` have byte-identical PNG SHA-256 values to the corresponding Normal Game captures on the isolated Zeus fallback. Earlier narrative/credit frames differ by a few animation frames and were reviewed visually. This is a pixel-level checkpoint for the previously broken Death Match end card and Game Over, within these two selected replays.

The helper scratch **does not yet pass the full matrix**. Selected Jack (ID 15) on AES completed all 12 Death Match wins and reached native bank 0/stage `$1F` with no CPU exception, but remained in state 7 on a frozen ROUND BONUS/stage image for over 17,500 frames. It never reached Game Over or title; every captured post-final PNG was byte-identical. The original failure is preserved at `work/ending_matrix/full-dm-ending-helper/aes-fighter-15/`. Jack's final arena happened to be stage `$18` in that run. A separate controlled replay changed only the twelfth arena to stage `$15` through the existing diagnostic override (`$105F7E=A5`, `$105F7F=15`), verified combat 12 actually loaded stage `$15`/bank 2, and still timed out on the same bonus image. This rules out stage `$18` as a necessary condition. Jack's countdown RAM `$10B076` stayed `FFFF` with zero writes through ending +17,000; the `$10C283` signal went `FF→00` at PC `$028A40` and stayed there. Normal Game Jack on the prior Zeus scratch proceeded from first stage `$1F` write PC `$028A54` to shared PC `$02ACF4` roughly 1,644 frames later and finished. The Death Match Jack run never reached that shared write. Native object and foreground state are under investigation; no production fix is claimed here.

The completed helper grid is **36/38 PASS**: every fighter except Jack passed on AES and MVS. Both Jack cells timed out after 12/12 wins with bank-0/stage-`$1F` handoff and zero observed native exceptions, and the MVS capture shows the same frozen bonus panel. Its pinned manifest and aggregate results are `work/ending_matrix/full-dm-ending-helper/{manifest.json,campaign-results.json}`. Isolated Jack controls show that forcing final arena `$15`, resetting the object-column base `$107204=0048`, resetting Death Match flag `$105F00=0`, or clearing foreground relay `$10EB40=0` each still leaves Jack frozen. These are diagnostic RAM interventions, not ROM changes.

A read-only Normal Jack replay on the same helper P1/P2 did pass. Comparing RAM after the first native Jack stage-`$1F` write showed that the Death Match layer flag `$10820E` remained `$0010`, while Normal's was zero; the Jack countdown was never initialized on Death Match. A **single diagnostic RAM write** `$10820E:0010→0000` at that first stage-`$1F` write PC `$028A54` made the Death Match Jack route pass: MAME's breakpoint at `$028A66` confirmed zero immediately before the layer renderer, the countdown was initialized to `$1400` at PC `$028A9A`, then the native ending, credits, Game Over and title completed with 0 CPU exceptions. The +480 Jack tower/dialogue and +5000 credits visually matched the Normal replay; ADK +8500, Game Over +120 and title PNGs were byte-identical. Evidence: `work/ending_matrix/jack-camera-reset-control/`. A source-level candidate that clears the stale Death Match layer flag is being tested; this RAM intervention alone does not qualify the release.

A second timing control moved that one RAM write earlier to the native final state-7 write PC `$011F88`, before the bank-0 helper and `$20028`; the flag remained zero at the exact `$028A66` breakpoint and Jack again passed the full Death Match route. This proves that the helper may clear it before the native ending call. The isolated ROM candidate `work/boss-dispatch/jack_camera_helper/whpdm.zip` (ZIP SHA-256 `db163b2120a96a933d89f435c3906e295c102e2a592f324a0058c2de83743ee5`, P1 SHA-1 `c883ff8a8e0a0e1b09b658ebcc1339e668376731`, P2 SHA-1 `d242ef038acb29d8e8612ccccdeb686529bf95e2`) adds that clear only on the active Death Match helper path. Pinned AES and MVS Jack pilots under `work/ending_matrix/dm-jack-camera-helper-id15/` both **PASS**: 12/12 wins, mapped bank 0 at the first native stage-`$1F` write, zero native CPU exceptions, ending → Game Over → title. All six key AES PNG captures on this ROM are byte-identical to the successful late RAM-poke control. The full corrected grid and per-fighter images have since been verified below.

A paired AES Jack visual replay on this ROM captured the native ending at +800, +1200 and +1600 frames in both Death Match and Normal Game. Each paired PNG is **pixel-identical** at 320×224: the vampire portrait, dialogue and palette agree exactly. The +480 snapshots differed during the transition/fade; later scrolling-credit offsets differ by several animation frames, while the ADK card, Game Over and title are byte-identical. The paired evidence is `work/ending_matrix/jack-camera-helper-visual-{dm,normal}-aes/`, including a local side-by-side contact image. Both replays again passed the accelerated full route with zero observed native exceptions. The complete 38-cell Death Match grid on this corrected scratch ROM completed in a separate output directory from the earlier 36/2 result.

Representative captures, full frame logs and pinned manifests remain under `work/ending_matrix/` locally; the repository excludes PNGs and ROM-derived binary evidence. The following captures document the **earlier diagnostic kits**, including their defects. The corrected-kit results follow below.

| Local PNG under `work/ending_matrix/` | SHA-256 | Manual observation |
|---|---|---|
| `durable-mvs2/ending-5000.png` | `17278a1b030e3ad05a40cdb0b5b42b9c0bc61a3d2ff7f233ea6b5c0afd98012f` | Clean Hanzou staff credits |
| `candidate-normal-aes18/aes-fighter-18/ending-480.png` | `bf214023fa843b2a0c9ef45fa7a5a91c1921ac4c3631549bd4121df6d71122f7` | NEO-DIO ending art and dialogue |
| `candidate-normal-aes17-table/aes-fighter-17/ending-8500.png` | `f1bd345b1c1dce62b9ab921166ad8f505f9923c51d789fb72c183c050f3a0460` | Zeus still in final arena, no credits |
| `candidate-dm-ending-aes2/aes-fighter-02/postfinal-5000.png` | `85050f53ee75aae0ab067514fc6abf993cdc7bfdffe326aff965e1bf41c97c39` | Death Match credits with colored left-edge shard |
| `candidate-dm-ending-aes2/aes-fighter-02/postfinal-8500.png` | `bcc8b0abc93aa2433b30b55497132a946c1bd2490b8d4dfed8396a359b7962c4` | Dark frame with shard instead of clean ADK card |

Ending length varies by fighter: Hanzou's state 7 lasted 9,375 frames on MVS, while Son Gokuu's lasted 10,238 on AES. A fixed frame offset cannot be assumed to show the same card for every fighter.

## Corrected kit: complete solo J1 matrix

The corrected local kit `work/boss-dispatch/jack_camera_helper/whpdm.zip` has ZIP SHA-256 `db163b2120a96a933d89f435c3906e295c102e2a592f324a0058c2de83743ee5`, P1 SHA-1 `c883ff8a8e0a0e1b09b658ebcc1339e668376731`, and P2 SHA-1 `d242ef038acb29d8e8612ccccdeb686529bf95e2`. Both full grids ran on these **same program ROM bytes** with MAME 0.276 and pinned AES/MVS BIOS files. Their manifests fingerprint the inner MAME ELF, launcher, XML, all 24 ZIP members, Lua drivers and native exception observer.

A read-only comparison with Python `zipfile` and SHA-256 over **every decompressed member** found the same 24 names and **zero differing ROM members** between this scratch ZIP and each packaged final kit: `work/jack_camera_release_candidate/QA_A/OUT/whpdm.zip` (ZIP SHA-256 `04d79d8b7dd855c65f28077667f33ebc592f1f8d0f572c06701d7ac87b5002dd`) and `QA_B/OUT/whpdm.zip` (`3eca8758aea1c8a20974efb102aecc16ffcc683a45b2d0294d0cf65e0387a9b4`). The container ZIP hashes differ because of packaging metadata; the game ROM bytes tested in the J1 grids are identical to the final QA_A/B contents. The input paths and per-member hashes are retained in the local manifests and the [76-cell evidence JSON](evidence/ending-campaign-matrix-2026-12-20.json).

| Solo J1 route | AES | MVS | Per-cell oracle |
|---|---:|---:|---|
| Normal Game, 19 selected IDs | 19/19 PASS | 19/19 PASS | 23/23 round wins, ten distinct regular opponents, native Zeus and NEO-DIO rounds, ordered ending → Game Over → title, native CPU exceptions 0 |
| Death Match, 19 selected IDs | 19/19 PASS | 19/19 PASS | 12/12 wins, first stage `$1F` write at native PC `$021780` with streak 12, bank selector 0 and mapped bank-0 ROM signature `002f:f130:002f:f14c`, ordered ending → Game Over → title, native CPU exceptions 0 |

The corrected Death Match run is `work/ending_matrix/full-dm-jack-camera-helper/`; the earlier helper run remains separately preserved at `work/ending_matrix/full-dm-ending-helper/` with **36 PASS / 2 Jack FAIL**. All captured PNG SHA-256 values for the 36 earlier passing cells are byte-identical on the corrected kit. Both formerly failing Jack cells now pass. In a separate AES Jack comparison, Death Match and Normal native ending images at +800, +1200 and +1600 are pixel-identical; the vampire portrait, text and palette agree. ADK, Game Over and title captures match as well.

The corrected Normal run is `work/ending_matrix/full-normal-jack-camera-helper/`. All 38 captured PNG sets are byte-identical to the earlier 38/38 Zeus-fallback grid, which was manually reviewed at ending +480 and credits +5000. I also reviewed the corrected Death Match ending +480 and credit +5000 images for all 38 cells: character scenes and scrolling credits are legible, with no persistent left-edge shard. IDs 7 and 13 are still in a native blue/black transition at +480; their Normal scenes were checked at +800 in separate replays. Zeus ID 17 deliberately shows common credits rather than a unique narrative panel. These are sampled visual checkpoints, not every animation frame.

The compact [76-cell evidence JSON](evidence/ending-campaign-matrix-2026-12-20.json) records the pinned inputs, per-cell route counters and phase transitions, and SHA-256 of every MAME log and capture. `tools/mame/export_campaign_evidence.py` independently reparsed all 76 logs and rehashed their PNGs before exporting it. The ROMs, WAVs, PNGs and full logs remain local under `work/`.

## Representative ending audio and solo J2 campaigns

`tools/mame/test_ending_audio.py` replayed the full Hanzou Normal campaign on the corrected kit with `-wavwrite` and read-only 68k→Z80/YM2610 taps. AES and MVS both passed the 23-win ending route and produced audible-output evidence in a 10.138-second credits window: AES had 50 sound sends, 50 Z80 latch reads, 737 FM key-ons, PCM RMS 1483.0 and 972,613 nonzero samples; MVS had 50/50/736, RMS 1496.4 and 972,556 nonzero samples. Both WAVs are 48 kHz stereo. The pinned report is `work/ending_matrix/ending-audio-final-c883/ending-audio-results.json`. This verifies mixed audio presence for one representative ending on each BIOS profile; it does not certify listening quality or all 19 themes.

A read-only Start2 entry pilot on the same program ROM reached AES **solo J2** Normal combat with `players=2`, using no J1 input or RAM mutation. With six Coin1 pulses, MVS Start2 reached a **two-player** combat (`players=3`). On the packaged final QA_A kit, an isolated **one Coin1** Start2 control never entered player combat by frame 6,000; an isolated **one Coin2** control set start request mask `$10FDB4=03` and `players=3` at frame 501, then entered two-player Normal combat. Thus none of these tested MVS Euro BIOS Start2/credit sequences established a solo J2 route; other BIOS/DIP credit configurations are outside this observation. The pinned traces are `work/ending_matrix/solo-p2-entry-final-c883/` and `solo-p2-mvs-{coin1,coin2}-qa-a/`.

An AES solo-J2 selected Jack (ID 15) **Normal** pilot on the final QA_A kit **PASS**: 23/23 round wins, ten distinct regular opponents, native Zeus and NEO-DIO rounds, and ending → Game Over → title with zero observed native exceptions. At first final state 7, `$10C14E=2` selected J2's fighter ID 15 over P1 CPU ID 18 for native ending dispatch. Jack's tower/dialogue and staff credits render cleanly in sampled captures. Its pinned case log and result are under `work/ending_matrix/normal-p2-qa-a-aes15/`.

A separate AES solo-J2 Jack **Death Match** pilot on the same final QA_A kit also **PASS**: 12/12 native wins, final state 7 with actor `$10C14E=2`, first stage `$1F` write at native PC `$028A54` with streak 12, bank selector 0 and mapped program words `002f:f130:002f:f14c`, then clean Jack scene, credits, Game Over and title with zero observed native exceptions. Evidence is under `work/ending_matrix/dm-p2-qa-a-aes15/`. The later full-grid Jack cells reproduced the isolated pilots' phase routes and all captured PNG hashes exactly.

The two pinned **AES solo J2** full grids on the final QA_A kit completed **38/38 PASS**. Normal Game passed 19/19 selected IDs with 23/23 round wins, ten distinct regular opponents, native Zeus and NEO-DIO rounds, actor `$10C14E=2`, ordered ending → Game Over → title and zero native CPU exceptions. Death Match passed 19/19 with 12/12 wins; an independent log check found ten distinct ordinary opponents, the native Zeus encounter/substitution, and NEO-DIO last in every cell. Each DM cell reached the first stage `$1F` write in mapped bank 0 with streak 12, entered the selected J2 character's ending (actor 2), then Game Over and title with zero native exceptions. Selected Zeus ID 17 uses native substitute ID 11 on these AES J2 runs and the deliberate common-credits fallback; selected NEO-DIO ID 18 keeps the native mirror.

The full results are `work/ending_matrix/full-normal-p2-qa-a/` and `full-dm-p2-qa-a/`. The [AES J2 evidence JSON](evidence/ending-campaign-p2-aes-2026-12-20.json) revalidates the 38 case logs, 38 sets of PNG hashes, exact QA_A ROM/BIOS/MAME pins, actor 2 and the MVS Coin1/Coin2 entry controls. I manually reviewed the AES J2 +480 ending panels: the expected character scenes/dialogue render without a persistent shard; IDs 7 and 13 are in their known blue/black transition at that instant. Normal J2 credits +5000, Game Over +120 and title captures are byte-identical to their J1 counterparts for all 19 IDs; Death Match J2 credits are byte-identical for 18/19, with Zeus one scroll step apart but clean. Death Match J2 Game Over +120 and title are identical for 19/19. This is sampled visual evidence, not continuous video inspection.

Natural consecutive combat, two-player campaign/Continue paths, and physical AES/MVS, MiSTer and NeoSD playback remain distinct from these accelerated MAME campaign checks.

The AES J2 result does not imply a **MVS solo J2** ending route: the tested MVS Euro BIOS Start2 sequences entered either no player game or two-player mode. Other BIOS/DIP credit configurations and native two-player ending behavior remain separate tests.

## Reproduce the corrected solo J1 grids

Use a fresh output directory for each command; add `--resume` only to continue a matching manifest after interruption. The current runner defaults still name older exploratory ROMs, so pass the explicit hashes shown here.

For the separately packaged final C32 A/B kits, `tools/mame/run_campaign_profile.py` supplies immutable `final-qa-a` or `final-qa-b` ZIP and P1/P2 pins to either runner. This separate launcher leaves the source hashes in the completed 76-cell manifests unchanged. For example, invoke `python3 tools/mame/run_campaign_profile.py normal --kit-profile final-qa-a --kit-dir work/jack_camera_release_candidate/QA_A/OUT` followed by the usual `--mame`, `--bios-dir`, `--output`, `--profile` and `--all-fighters` options. The launcher checks the ZIP and both program ROMs before executing MAME.

```sh
python3 tools/mame/test_normal_campaign.py \
  --mame work/mame-0.276/mame --kit-dir work/boss-dispatch/jack_camera_helper \
  --bios-dir work/mame-roms/bios \
  --expected-kit-sha256 db163b2120a96a933d89f435c3906e295c102e2a592f324a0058c2de83743ee5 \
  --output work/ending_matrix/repro-normal-final \
  --profile aes --profile mvs --all-fighters --jobs 2 --timeout 360

python3 tools/mame/test_campaign_matrix.py \
  --mame work/mame-0.276/mame --hashpath work/boss-dispatch/jack_camera_helper \
  --bios-dir work/mame-roms/bios \
  --expected-p1-sha1 c883ff8a8e0a0e1b09b658ebcc1339e668376731 \
  --expected-p2-sha1 d242ef038acb29d8e8612ccccdeb686529bf95e2 \
  --output work/ending_matrix/repro-dm-final \
  --profile aes --profile mvs --all-fighters --jobs 2 \
  --limit-frames 60000 --timeout 360
```

## Reproduce the AES solo J2 grids

Use the packaged QA_A kit whose ZIP SHA-256 is `04d79d8b7dd855c65f28077667f33ebc592f1f8d0f572c06701d7ac87b5002dd`. Both drivers select J2 through the native roster; only the opponent's life is shortened after 120 live frames. They require actor `$10C14E=2` at the ending. Use new output directories; `--resume` applies only to a matching existing manifest.

```sh
python3 tools/mame/test_normal_p2_campaign.py \
  --mame work/mame-0.276/mame \
  --kit-dir work/jack_camera_release_candidate/QA_A/OUT \
  --bios-dir work/mame-roms/bios \
  --expected-kit-sha256 04d79d8b7dd855c65f28077667f33ebc592f1f8d0f572c06701d7ac87b5002dd \
  --output work/ending_matrix/repro-normal-p2-qa-a \
  --profile aes --all-fighters --jobs 1 --limit-frames 60000 --timeout 360

python3 tools/mame/test_campaign_p2_matrix.py \
  --mame work/mame-0.276/mame \
  --hashpath work/jack_camera_release_candidate/QA_A/OUT \
  --bios-dir work/mame-roms/bios \
  --expected-p1-sha1 c883ff8a8e0a0e1b09b658ebcc1339e668376731 \
  --expected-p2-sha1 d242ef038acb29d8e8612ccccdeb686529bf95e2 \
  --output work/ending_matrix/repro-dm-p2-qa-a \
  --profile aes --all-fighters --jobs 1 --wins 12 \
  --limit-frames 60000 --timeout 360
```

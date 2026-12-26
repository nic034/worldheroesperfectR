# Development roadmap

## P0 — Boss lifecycle and regression

- [x] Unlock Zeus, NEO-DIO and Son Gokuu in the native selection screen.
- [x] Test all three fighters in NORMAL and DEATHMATCH on AES and MVS.
- [x] Use the native PRNG for Deathmatch arenas involving unlocked fighters.
- [x] Fix the crossed-fighter corner deadlock at the end of Deathmatch.
- [x] Exercise nine accelerated win/loss/draw result scenarios and two 12-win campaigns.
- [x] Complete the accelerated result-path matrix for the 19 playable fighters on both controller sides and AES/MVS: 608/608 Normal and Death Match win, loss, draw and Time Over cells, plus 76/76 Death Match saw-trap KO cells. The final candidate qualifies these 684 cells through pinned earlier-ROM replays, an exact program-byte transfer and 64/64 direct final-ROM smoke cells. This checks native result routing after 120 live frames; it does not prove natural full-health combat. [Outcome matrix](COMBAT_OUTCOME_MATRIX_2026-12-20.md).
- [x] Qualify the complementary winner-by-Time-Over and winner-by-saw-trap routes on both sides and BIOS profiles: 228/228 additional cells on the final ROM, for 912/912 qualified accelerated result paths overall. One MAME `IN5` startup failure is retained alongside two unchanged-input passing replays. [Outcome matrix](COMBAT_OUTCOME_MATRIX_2026-12-20.md).
- [x] Add an independent, input-only full-life gameplay runner with strict match/Continue/campaign evidence and ROM-free negative controls. [Natural gameplay qualification](NATURAL_GAMEPLAY_QUALIFICATION.md).
- [x] Add full-round Death Match raster/VRAM and native solo-win bank checks to the natural runner, plus native cadence measurements in both modes and ROM-free controls. Native C32 telemetry now recorded; matched performance baseline remains pending. [Live report](MAME_LIVE_RECOVERY_2026-12-26.md).
- [ ] Test natural consecutive matches, boss mirrors, complete endings, music, credits, Continue, Game Over and return to title. Seven of eight final-observer C32 cases and 18/21 selected exact-standard natural scenarios passed the combined gate (including four MVS versus and a Turbo Continue); three standard-layout AES DM cases retain raster failures. Complete natural campaigns and all roster/versus coverage remain open. [Standard baseline](MAME_STANDARD_VISUAL_BASELINE_2026-12-26.md).
- [x] Complete the pinned accelerated solo J1 campaign and ending grid for all 19 fighters on AES and MVS in both Normal Game and Death Match: 76/76 routes passed, including credits, Game Over and title return. These accelerated runs do not qualify natural full-life fights. [Campaign and ending matrix](ENDING_CAMPAIGN_MATRIX_2026-12-20.md).
- [x] Complete the AES solo J2 accelerated campaign and ending grid: 38/38 routes passed across Normal Game and Death Match, with native ending actor J2, credits, Game Over and title return. Tested MVS Euro BIOS Start2/Coin1 and Coin2 routes did not establish solo J2; other MVS credit configurations and natural full-life fights remain open. [Campaign and ending matrix](ENDING_CAMPAIGN_MATRIX_2026-12-20.md).
- [x] Complete the strict 1,444-cell ordered fighter-pair entry grid on the exact final ROM: every one of the 19 × 19 ordered pairs in both modes and on both AES and MVS reached 180 stable combat frames. Three pre-selection MAME `IN5` failures remain recorded; each route passed twice on unchanged-input replays. This does not qualify natural full bouts or every arena. [Pairwise matrix](PAIRWISE_COMBAT_MATRIX_2026-12-20.md).
- [ ] Audit every character-indexed table for IDs 17–19, including both player sides, CPU AI and ending dispatch.
- [x] Correct the Death Match oil-arena bar overlap and Japanese victory-quote palette; pass the AES/MVS MAME arena matrix and C32 alias bench. The strict Continue hardware-contract bench still reports the existing `0x2FFFFE` bank byte writes. [Visual-fix report](DEATHMATCH_VISUAL_FIX_2026-12-20.md).
- [ ] Qualify the Japanese victory dialogue and Death Match bar corrections on physical NeoSD; verify portraits, VS screens and all languages.
- [x] Verify title entry, warm reset and both game modes on AES and MVS using the published kit. Check all eight Death Match arenas on AES. [Release tests](RELEASE_RESTORATION.md#title-reveal-release).
- [x] Re-run the complete 38-scenario regression suite against the published compact release: 30/38 scenarios passed per platform on 5 December; the eight background/raster cases reported anomalies. This is a completed replay, not a fully passing release. [Results](../patches/README.md).
- [x] Re-run the eight arena background/raster cases on both platforms with the corrected measured-frame coverage checks. The cadence kit passed the 8 px floor assertion in 5 of 16 replays. [Per-arena results](WHPR_DEATH_MATCH_2026-12-12.csv).

- [x] Qualify all 64 directed Death Match arena transitions for each speed on each AES layout (normal and simulated C32): 256/256. Qualify 54 targeted MVS next-fight transitions. Export data verification passes for all formats; see [matrix and limits](DEATHMATCH_TRANSITION_MATRIX_2026-12-20.md).
- [ ] Obtain the planned standard NeoSD/AES hardware retest of the corrected C32 image, including the reported stage exit and Janne/Fuuma natural campaigns in both speeds. The two dated exports are byte-identical; [acceptance checklist and exact version](NEOSD_HARDWARE_FOLLOWUP_2026-12-20.md).
- [x] Strengthen the transition test runner with late MVS bank instrumentation, mandatory complete coverage and a separate strict floor/VRAM gate; add ROM-free CI tests. [December 26 test-bench update](MVS_TRANSITION_GATE_2026-12-26.md).
- [x] Observe 64/64 ordered MVS pairs per speed on both standard and C32 layouts, plus 22 critical edges per speed on each, with native bank proof; the combined raster verdict remains FAIL. [C32 live report](MAME_LIVE_RECOVERY_2026-12-26.md) · [Standard baseline](MAME_STANDARD_VISUAL_BASELINE_2026-12-26.md).
- [x] Reconstruct the verified standard payload from both supported original variants; record 32/32 controlled arena cases, 96 PNG and 96 VRAM checkpoints, and require strict matched comparisons before game-code release. [Baseline and gate](MAME_STANDARD_VISUAL_BASELINE_2026-12-26.md).
- [ ] Correct the reproduced 12/28 px MVS and 10–15 px AES floor alerts; repeat the full matrix on exact standard and C32 candidates with matched latency and visual baselines. No floor fix or IPS change yet.
- [ ] Qualify the other ROM formats on physical target hardware / their actual cores. Current export data checks do not certify physical timing.

## P1 — Gameplay corrections

- [x] Fix the blockable final hit of Son Gokuu's normal throw.
- [ ] Reproduce and fix taunt freeze/invulnerability, wake-up throw loops and autoguard timing.
- [x] Reproduce Jack's dash LK corner loop and add four frames of recovery; targeted AES/MVS tests passed. [Report](ANTI_LOOPS_2026-11-29.md).
- [ ] Expand Jack matchup, side and legitimate combo validation.
- [x] Reproduce Captain Kidd's crouching HP hop loop and add five landing recovery frames; seven selected AES/MVS scenarios passed. [Report](ANTI_LOOPS_KIDD_2026-11-29.md).
- [x] Reproduce standing HK hop loop and verify existing five-frame fix, including actual jump escape. [Report](ANTI_LOOPS_KIDD_HK_2026-11-29.md).
- [ ] Expand Kidd validation (other opponents, side, legitimate combo links).
- [x] Reproduce Hanzou Dash HK ABC dizzy loop and add four frames to each grounded ABC pose; targeted AES/MVS NORMAL/DM scenarios passed. [Report](ANTI_LOOPS_HANZOU_2026-11-29.md).
- [ ] Expand Hanzou validation (Dash HP, legitimate ABC links, both sides and matchups).
- [x] Reproduce Muscle Power weak Lariat loop and add four frames before the cancel window; AES/MVS NORMAL/DM targeted tests passed. [Report](ANTI_LOOPS_RECOVERY_2026-11-29.md).
- [x] Break NEO-DIO's short-hop aerial HK loop and preserve the four-hit first hop. The reference reaches KO without a gap in MVS NORMAL from both player sides. [J1/J2 report](ANTI_LOOPS_SIDES_2026-11-29.md).
- [x] Reproduce Ryoko's dash crouching MP infinite to KO on the stock cartridge and qualify the four-frame recovery fix. The tested ordinary crouching MP link still combos. [Ryoko report](ANTI_LOOPS_RYOKO_2026-11-29.md).
- [x] Verify the Muscle Power weak Lariat fix in MVS NORMAL from both player sides. [J1/J2 report](ANTI_LOOPS_SIDES_2026-11-29.md).
- [ ] Reproduce Muscle Power's separate documented whiff Dropkick loop against a crouching Ryofu on cartridge. [Cartridge test results](ANTI_LOOPS_DROPKICK_2026-11-29.md).
- [ ] Expand Muscle and NEO-DIO matchup and legitimate combo validation, including alternate hops and the throw-to-Super route.
- [x] Measure grounded Zeus and NEO-DIO damage against the rest of the cast and tune selected attacks. Verify both sides in NORMAL and selected Death Match replays. [Damage measurements](PATCHER_VALIDATION.md#zeus-and-neo-dio-versus-damage).
- [x] Add the Standard and Turbo choice after fighter confirmation, with a single setting chosen by P1 in versus. Verify both speeds across the Death Match arenas on AES and MVS in MAME. [Speed selection and replays](PATCHER_VALIDATION.md#standard-and-turbo-in-the-ips-kit).
- [x] Restore the original native direction-delay result in Standard and Turbo. Verify straight and diagonal jumps and transitions through actual controller inputs in MAME. [Direction-input fix](PATCHER_VALIDATION.md#jump-direction-input-fix).
- [ ] Check the speed selector and combat on MiSTer and physical Neo Geo. Expand combo, trap and prolonged panning coverage.
- [ ] Audit boss hitboxes and projectile priority; distinguish intended mechanics from defects.
- [x] Reject out-of-range MVS round duration before BCD conversion; preserve valid settings (14 comparison sessions, 3 regression tests). See [stock bug audit](KNOWN_BUGS_2026-11-29.md).
- [ ] Investigate remaining MVS backup RAM symptoms, other invalid soft-DIP values, projectile reflection and introduction tile corruption. CD-specific crashes are reference-only, not cartridge bugs.

## P1 — Graphics and audio

- [ ] Fix intermittent saw-stage background disappearance and ring-floor clipping; compare equal camera/player positions with WH2.
- [ ] Verify ring crowd sprites, raster CPU budget and per-line sprite limits. Keep the experimental safe-return classification opt-in until qualified.
- [x] Restore contrast for MVS LEVEL/CREDIT in MODE SELECT. Test the solo and versus Continue routes in MAME and record both selection screens. [Current kit and checkpoints](PATCHER_VALIDATION.md#current-compact-kit).
- [ ] Check the reported PLAYER SELECT mosaic after Continue on the player's hardware and collect the exact kit fingerprint. [Issue #7](https://github.com/nic034/worldheroesperfectR/issues/7).
- [x] Route the MVS credit writer through the existing raster checkpoint. Across eight replays per system, floor offsets above 8 px fell from 170 to 27 frames on MVS and stayed at seven on AES. [Per-arena comparison](PATCHER_VALIDATION.md#mvs-floor-raster).
- [x] Reduce the Jungle interrupt cost in the six Kidd routes and the Zeus control on both MAME profiles. Check the eight arenas in Standard and Turbo. [Jungle results](PATCHER_VALIDATION.md#jungle-interrupt-timing).
- [x] Trace the two MVS `0x16` decor alerts in the centered Zeus kit to a foreground sprite chain entirely outside the viewport. [Earlier measurements](PATCHER_VALIDATION.md#follow-up-on-the-centered-zeus-kit-328c356).
- [x] Update the `0x16` floor and foreground timing and replay the AES Turbo report in MAME. [Pan and combat measurements](PATCHER_VALIDATION.md#saw-arena-floor-and-foreground).
- [ ] Replay the Saw arena pan on physical AES and MVS and measure the remaining offsets under heavy sprite loads.
- [x] Move the Water arena foreground relay earlier and pair its floor updates. The previous MVS Turbo sprite 300 visible-line write is no longer observed; the four primary pans and four P1 combat routes passed in MAME. [Water comparison](PATCHER_VALIDATION.md#water-arena-floor-and-foreground).
- [ ] Qualify the Water floor/decor correction on physical AES, MVS, NeoSD and MiSTer; expand combat coverage to other fighters and P2.
- [x] Apply the paired floor renderer to stages 19, 1A and 1B and verify regular/alternate pans, guarded combat and traps under MAME. [Measurements](PATCHER_VALIDATION.md#additional-arena-floor-timing).
- [ ] Expand the stage-17 combat-route coverage in Turbo and Standard, and solve the remaining Saw combat offsets without a peak or cadence regression. Physical validation remains open.
- [x] Add ROM-free regression controls for the late foreground write, offscreen and wrap cases, actual Standard/Turbo coverage and reserved-palette checks with alternate start frames. [Observer gates](PATCHER_VALIDATION.md#decor-observer-regression-gates). The observer tests alone do not resolve game timing defects.
- [x] Requalify the current input-decoder kit with all 32 primary arena pans and add a fail-closed differential matrix runner (including alternate starts). [MAME evidence](PATCHER_VALIDATION.md#jungle-raster-follow-up--2026-12-16).
- [x] Correct the targeted Jungle HUD raster skips in the stage-local installer, without additional IRQ instructions or increased observed latency. All six complete Turbo pans meet the 8 px limit. [Qualified update](PATCHER_VALIDATION.md#jungle-stage-local-hud-raster-threshold).
- [x] Correct the independent Jungle SCB2 `$BE1C/$BE1E` raster skips. All 13 complete Jungle pans pass; the incomplete AES Standard 2360 observation improves from 10 to 5 px but remains excluded from the complete matrix. [Qualified update](PATCHER_VALIDATION.md#jungle-stage-local-scb2-fill-restoration).
- [x] Implement stage-local raster resume fixes for the pre-existing floor offsets in stages 17, 19 and 1B. Focused primary and alternate-pan measurements and reproducible P2 source are recorded here. [Residual arena results](PATCHER_VALIDATION.md#residual-arena-stage-local-raster-recovery).
- [ ] Verify these floor corrections and raster timing on physical AES/MVS, NeoSD and MiSTer; expand the sprite-load and combat paths beyond the measured replay coverage.
- [ ] Capture the reported Satellite Beam audio issue on MiSTer. [FPGA capture procedure](MISTER_AUDIO_VALIDATION.md).
- [ ] Verify all transformed fighters and their hazard reactions.
- [ ] Complete mode-select music if feasible. Existing WH2 Deathmatch music and SSG effects remain integrated.

## P2 — Distribution and hardware

- [x] Add a hardware-contract bench with synthetic CPU fault controls, trace-integrity gates and separate physical qualification status. [Usage and limits](HARDWARE_BENCH.md).
- [ ] Run the complete hardware-instrumented game matrix with original ROM inputs and retain every intermittent failure.
- [ ] Qualify every arena and boss on physical AES and MVS, including resets and cartridge banking.
- [x] Publish the reproducible IPS kit with the matching patcher, manifest and MAME software list. [Published-file audit](PATCHER_VALIDATION.md#title-reveal-kit-verification).
- [ ] Publish the approved title artwork used by the source build.
- [ ] Translate remaining historical reports and user-facing documentation into English without changing recorded results.

## Roster expansion

- [x] Center the existing Zeus slot. Verify the portrait and cursor for both controllers before and after Continue. [Replay results](PATCHER_VALIDATION.md#centered-zeus-slot).

### Twentieth fighter (Neo Geegus request)

- [x] Prepare relocation of the four cursor direction tables at `0x1E462`, `0x1E476`, `0x1E48A` and `0x1E49E` and the positions at `0x1E4B2`. Verify the original entries and reserve an unreachable ID `20` in the developer build.
- [x] Verify the eight native state-reader ABIs and the existing Death Match trap allocation against the current rebuilt program pair. Add a structural contract for a separate, disabled state row, covering all six combat windows. [Integration preflight](ROSTER_INTEGRATION.md).
- [x] Screen fixed and banked storage, qualify a fragmented state-row model, inspect all attack/collision directories and the common lower-C32 sprite capacity; provide a deduplicating indexed-frame importer. No physical allocation has been proven, no gameplay hook installed. [Phase 2 findings](ROSTER_INTEGRATION.md#phase-2-allocation-reader-routing-and-resource-budget).
- [x] Assemble and verify a synthetic 68000 fragmented-row helper, reject its native cycle overhead for production, qualify explicit collision readers and identify five existing indexed ID-20 auxiliary rows and additional dispatch boundaries. [Phase 3 findings](ROSTER_INTEGRATION.md#phase-3-machine-word-probe-and-collision-reader-qualification).
- [ ] Allocate the new fighter's `0x180` class entries and `0x180` script pointers. The class table at `0x59C84` ends immediately before the damage-resistance data at `0x5B904`. The pointer at `0x5D500` leads to the script table at `0x5D52C`, with ID 20 starting at state index `0x1C80`. Qualify the new tables in the normal program window and all five Death Match combat banks. Include knockdowns, fire, electricity, wall and floor traps.
- [ ] Allocate newly authored portrait, animation, collision, palette and audio resources. Confirm that the standard and C32 exports resolve every sprite reference and remain within the compact bank and sprite-address limits.
- [ ] Validate both controllers, the CPU opponent and stage dispatch, joins, Continue, attract, endings and save handling for the new ID. Enable the slot only after its combat data and presentation are complete.

The supplied WH2 archive passed MAME 0.276's `wh2` ROM audit. Its P1 CRC is `65a891d9`. The expansion plan covers the slot and the data required by the engine.

The compact program has two class readers at `$153BA` and `$1548E`. Six instructions load the script-table pointer at `$153DA`, `$154AE`, `$160A6`, `$1614E`, `$16202` and `$16310`. The latter four cover script inspection and alternate dispatch as well as ordinary animation. The roster builder verifies these eight instructions and all 7,296 native script pointers before moving the selector tables. It found 7,141 aligned pointers in fixed P1 and 155 in the program bank window. The new class and pointer rows need 1,920 bytes in total. The audit found no single uniformly padded region of that size shared by the normal combat window and all five compact Death Match banks. This favors a separate lookup for ID 20.

`relocate_selector_tables` in `tools/build/roster.py` prepares four 21-entry direction tables and a 21-entry position table. The preview command `python3 tools/build/turbo_preview.py OUT work/roster-preview --reserve-roster` reserves the range starting at `$2ED40`, separate from the speed menu and recovery code. A byte comparison verified the directions and coordinates of all existing fighters. The ID 20 entries stay unreachable. Four replays with the reservation and the recovery hook passed in Normal Game and Jungle on AES and MVS, including J2's attempted speed selection and J2's shortened Dragon Wave after J1 selected Turbo. Combat scripts, collision data, portrait and ending dispatch for ID 20 are still open.

The selector reservation accepts the current IPS kit. The kit has 19 playable fighters. ID 20 still needs a proven allocation, actual reader hooks, a separate attack group, complete combat data and original or authorized resources. The December 17 preflight and Phases 2–3 are source-only; none changes the IPS kit or qualifies new gameplay.

## Historical references

[Architecture](ARCHITECTURE.md) · [Deathmatch implementation](DEATHMATCH_COMBAT.md) · [Historical 38-scenario run](BUILD_2026-11-29.md) · [Full title and reboot tests](FULL_TITLE_AES_MVS_2026-11-29.md) · [Roster tests](ROSTER_RANDOM_2026-11-29.md) · [Merge](MERGE_BRANCHES_2026-11-29.md) · [Boss results](BOSS_ENDINGS_2026-11-29.md)

Do not mark a scenario complete based solely on a successful build or an accelerated partial campaign.

## Release follow-up

The title-reveal kit includes the seven restored P1 fixes. The timer and full selector results are recorded against the previous restored build. Replay every anti-loop scenario against the current release. [Release history](RELEASE_RESTORATION.md).

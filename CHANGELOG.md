# Revision history

This log follows the `main` branch, newest first. **The latest game payload modification is the January 1 R18 isolated bounded CPU recovery correction.** Historical test-only commits are identified separately. For
revisions preceding the available Git history, see
[release restoration](docs/RELEASE_RESTORATION.md).

## January 1, 2027

- **R18 bounded CPU recovery:** 118 program bytes only, restored two CPU recoveries with third-fall termination in directed AES/MVS tests; both human controls untouched. No timing experiment promoted. [R18 evidence](docs/MISTER_FIELD_R18_2027-01-01.md).
- **R17 victory dialogue margin:** 96 data bytes only; 1,100 paired Normal/DM captures, four exact combat traces, both stock A/B builds. Saw HUD candidate rejected for increased raster skips and missed update. [R17 evidence](docs/MISTER_FIELD_R17_2027-01-01.md).

- **R16 diagnostics and patcher refresh (no game payload change):** merge the
  strict raster/cadence, sprite PC/VRAM, SCB3 restoration and VBlank
  accounting tests, plus the original field issue tracking. Add a pinned
  ROM-free `--check-kit` command, keep both A/B stock paths, preserve the
  two nested IPS stages, XML, release manifest and C32 overlay byte-for-byte.
  R16 candidates failed strict cadence qualification, so no experimental
  program code is promoted. [R16 report](docs/MISTER_FIELD_R16_2027-01-01.md)
  · [Original bug list](docs/WHPR_INITIAL_BUGS_2027-01-01.md).

## December 28, 2026

- **Death Match palette animation guard:** suppress the native WHP palette sequencer during active DM, preventing AES background overwrites in slots C4/C6 (factory safety stripes and Jungle truck wheels). A 27-byte P1-only delta preserves the existing hardware layouts, graphics, sound and C32 overlay. 46/46 Geolith palette cases, 8/8 targeted MAME raster cases and both stock ZIP rebuilds passed. Native Normal mode palette writes were unchanged. The reported exact blue frame and any non-palette flicker still require field reproduction. [Evidence](docs/GEOLITH_DM_PALETTE_2026-12-28.md).

- **Cold-start audio gate (tests only):** 36/36 Geolith standard-layout profiles passed, covering 72 cold/reset combat entries and 216 raw stereo PCM windows, including 72 intentionally muted downstream windows and verified recovery. Western Death Match/Turbo, protected/persisted cards and pristine upstream checks passed. The two predecessor controls also passed; the original USA/EU cold silence is still unconfirmed. New input-only harness, matrix, read-only RetroArch settings preflight and aggregate evidence. No ROM/IPS change. [Report](docs/GEOLITH_COLD_AUDIO_GATE_2026-12-28.md).

- **Geolith field fixes:** preload the existing Z80 RAM extension before the native BIOS reset-command cleanup, fixing persistent post-transition silence; no music or sample data changed. Suppress the in-game memory-card save/load UI in MVS while retaining AES saves and MVS backup RAM. Hanzou Down selects Zeus; Zeus Up returns to Hanzou, and Fuuma Down retains access. The compact P1 changes three bytes, M1 five bytes. P2, S1, V-ROMs and all C-ROMs are unchanged.
- **Qualification:** 608 real controller direction transitions across the standard and C32 layouts (19 fighters × four directions × AES/MVS × J1/J2 × two layouts), eight successful Zeus selection-to-combat runs and six standard-layout normal-mode audio/card trials. AES accepted and wrote a save; all three MVS regions retained sound on the following game without a game DATA SAVE prompt. The cold USA/EU report was not reproduced. Historical floor/raster gate failures and physical hardware qualification remain open. [Evidence and scope](docs/GEOLITH_NAVIGATION_CARD_RELEASE_2026-12-28.md).

## December 26, 2026

- **Exact standard visual baseline and strict release comparison:** rebuilt
  the same published payload from both original versions, passed all 32
  controlled DM stage/profile/speed cells with 96 PNG and 96 VRAM checkpoints,
  passed all 128 exhaustive standard-layout MVS handoffs, and
  live-reproduced the 12/28 px MVS critical faults across 44 further handoffs. All 16 selected natural
  matches completed; 13 pass the combined gate, three AES DM fights retain
  10–15 px raster failures. Four additional MVS versus matches and one
  Turbo Continue pass (18/21 targeted combined scenarios). Corrected the native solo DM draw-prompt parser
  without waiving those failures. Strict visual comparison requires actual
  checkpoint files and blocks unexplained PNG/VRAM differences. Test-bench
  and documentation only; release remains FAIL, no IPS change.
  [Standard baseline](docs/MAME_STANDARD_VISUAL_BASELINE_2026-12-26.md).

- **Live MAME recovery and regression gate:** restored MAME 0.276 and ran
  the owner's exact December 20 C32 payload. All 128 exhaustive MVS ordered
  transitions and 44 additional critical handoffs completed with bank proof;
  the critical walks reproduced the 12/28 px floor faults. Default full
  coverage now includes these route contexts. Corrected three natural
  observer issues; seven of eight final-observer input-only gameplay cases
  passed, including MVS Turbo Continue. AES DM reported a 10 px floor fault.
  Combined release gate remains FAIL; exact standard export and complete
  natural campaign coverage remain open. No ROM/IPS change.
  [Live evidence and scope](docs/MAME_LIVE_RECOVERY_2026-12-26.md).

  Earlier infrastructure milestones below are historical.

- **Natural full-round video and bank gate:** require full-round Death Match
  raster/VRAM evidence and native solo-win bank handoffs; record Normal/DM
  cadence and retain floor alerts, including late-match faults. The 17 new
  ROM-free tests pass; live qualification is still blocked. No IPS bytes
  changed. [Scope and limitations](docs/NATURAL_GAMEPLAY_QUALIFICATION.md#full-round-raster-native-bank-and-cadence-follow-up-december-26).

- **Natural gameplay test infrastructure:** add an input-only full-life match,
  solo Continue and campaign gate across AES/MVS, both modes and speeds. The
  synthetic observer tests pass; the 3,344 independently selectable natural
  cases remain planned, not executed. No game/IPS bytes changed.
  [Qualification and procedure](docs/NATURAL_GAMEPLAY_QUALIFICATION.md).

- **Test bench and documentation only:** harden the Death Match transition
  runner. MVS selects the existing late bank tap; a full run requires 64
  directed edges per speed, verified native bank writes and a separate raster
  gate (8 px maximum, no out-of-table writes, invalid A6 or bad VRAM resumes).
  A supplied baseline also gates matched-route metric increases. Unit tests
  and archived-evidence checks pass. No fresh MAME game execution or ROM
  correction is claimed. The two MVS floor offsets and 74 untested transition
  cells remain open. [Follow-up and procedure](docs/MVS_TRANSITION_GATE_2026-12-26.md).

## December 20, 2026

**Hardware follow-up:** the contact is expected to test on standard NeoSD / AES.
The two C32 exports at 18:52:57 and 19:16:07 CET are byte-identical (84,283,392
bytes, same SHA-256). The ROM remains `31654ca`; no new IPS delta. Physical
results are pending. [Acceptance checklist](docs/NEOSD_HARDWARE_FOLLOWUP_2026-12-20.md).

Complementary qualification: [Death Match transitions and export matrix](docs/DEATHMATCH_TRANSITION_MATRIX_2026-12-20.md).
256/256 AES transitions (normal and simulated C32, both speeds) and 54 targeted
MVS transitions reached the next fight without a reset or exception. Two
historical MVS floor offsets (12 and 28 px) remain open. All exported formats
passed the data checks; no new ROM delta.

Latest replay: [targeted Janne/Fuuma and Zeus/Janne scenarios](docs/RASTER_TRANSITION_JANNE_FUUMA_2026-12-20.md)
for the reboot after Exploding Spike. The `31654ca` kit passes where the two
previous optimized versions fail; no additional ROM delta.

| Commit | Type | Revision and qualification |
| --- | --- | --- |
| [`b0f6018`](https://github.com/nic034/worldheroesperfectR/commit/b0f6018f2160f3210067af53183320d2403e869b) | Qualification | 256/256 AES transitions (normal MAME and simulated C32, Standard/Turbo); 54/54 targeted MVS transitions without reboot or exception. Two historical MVS floor offsets (12 and 28 px) remain open; all exports pass data checks. [Matrix and limits](docs/DEATHMATCH_TRANSITION_MATRIX_2026-12-20.md). |
| [`532c708`](https://github.com/nic034/worldheroesperfectR/commit/532c708eb2ce45a7203d263e957ba80f45f8dd4d) | Qualification | Reproduce the reboot after Exploding Spike and confirm the correction in MAME with Janne and Fuuma, including a targeted Zeus/Janne replay. [Report](docs/RASTER_TRANSITION_JANNE_FUUMA_2026-12-20.md). |
| [`17a5f3b`](https://github.com/nic034/worldheroesperfectR/commit/17a5f3ba2d5dcef23abffb71a1bf2bc93e70b98f) | Qualification | 19 × 19 ordered fighter pairs, both modes, AES and MVS: **1,444/1,444 fight entries qualified**, with 180 stable frames. 1,441 initial runs passed; three failed in MAME before selection (`IN5`). Each affected route passed twice on unchanged-input replays; all seven replays, including one further `IN5`, remain in the [evidence](docs/PAIRWISE_COMBAT_MATRIX_2026-12-20.md). This matrix does not qualify complete fights. |
| [`5cd2d64`](https://github.com/nic034/worldheroesperfectR/commit/5cd2d64f661b62ab9343763e58f92873147b9f81) | Qualification | **38/38 accelerated solo P2 campaigns** passed on AES, Normal and Death Match: P2 character ending, credits, Game Over and return to title. The MVS solo P2 route is not yet established. [Report](docs/ENDING_CAMPAIGN_MATRIX_2026-12-20.md). |
| [`6f1a122`](https://github.com/nic034/worldheroesperfectR/commit/6f1a122) | Qualification | Add **228 complementary winner routes** via Time Over and the saw trap on the final ROM, bringing the accelerated outcome matrix to **912/912 qualified routes**. One MAME `IN5` startup failure and two successful replays are preserved. [Report](docs/COMBAT_OUTCOME_MATRIX_2026-12-20.md). |
| [`31654ca`](https://github.com/nic034/worldheroesperfectR/commit/31654ca) | **ROM and IPS kit** | Restore bank 0 before Death Match endings, correct Jack's camera state, route Zeus to the shared credits and restore the cross-bank raster classifier for stages `0x17` and `0x18`. The kit, patcher and XML are published in [`patches/`](patches/). **76/76 accelerated solo P1 campaigns** passed on AES/MVS, Normal and Death Match, with ending, credits, Game Over and title return. [Qualification and fingerprints](docs/PATCHER_VALIDATION.md#combined-ending-and-bank-handoff-release-20-december-2026). |
| [`4702b48`](https://github.com/nic034/worldheroesperfectR/commit/4702b48) | **ROM and IPS kit** | Correct overlapping Japanese status glyphs on the life bar of the Death Match oil arena (`0x15`) and Zeus's Japanese victory-quote palette. Visual AES/MVS MAME verification and C32 checks passed; physical NeoSD verification pending. [Report](docs/DEATHMATCH_VISUAL_FIX_2026-12-20.md). |
| [`c161cdc`](https://github.com/nic034/worldheroesperfectR/commit/c161cdc) | Test bench | Qualify two-player Continue and stabilize the trap replay in the MAME bench. [Hardware bench](docs/HARDWARE_BENCH.md). |

## December 19, 2026

| Commit | Type | Revision |
| --- | --- | --- |
| [`a92e7d9`](https://github.com/nic034/worldheroesperfectR/commit/a92e7d9) | Test bench | Wait for both players to confirm the mode in the Continue scenario before checking assertions. |
| [`e5f67b2`](https://github.com/nic034/worldheroesperfectR/commit/e5f67b2) | Earliest available Git revision | Project snapshot with compact animation-command storage and an adjusted sound-cue decoder. It includes earlier work but is not a detailed history of each individual change. [Architecture notes](docs/ROSTER_INTEGRATION.md). |

## Current kit identification

| File | SHA-256 |
| --- | --- |
| [`patches/WHPR_IPS.zip`](patches/WHPR_IPS.zip) | `afac4ad772dcd0c843c3c229276f9915afa35807cdd5ee0cf2f5323f65caafbf` |
| Generated standard `WHPR.neo` | `9d8481cb67549ca3c69f1538cee7ac951946b871cd06374be0c957b4c3edb246` |
| Generated `WHPR_NeoSD_C32.neo` | `19548b9bc07b9da67bca11ecd3754cefdcdb517c72610e7943c938a8e06fa93f` |

These fingerprints identify the [current compact kit](docs/PATCHER_VALIDATION.md#current-compact-kit).
The [checksum file](patches/SHA256SUMS) covers the IPS ZIP, standalone patcher
and XML distributed in `patches/`.

## Qualification still open

- The outcome and ending matrices use accelerated fights. Full-life natural
  fights, every attack against every defense, and their endings still need
  broader coverage.
- The solo P2 campaign is qualified on AES only. Other MVS credit settings and
  validation on NeoSD, MiSTer and physical consoles remain outstanding.
- The hardware bench still detects inherited byte writes to the bank-register
  mirror `0x2FFFFE`. The three initial MAME `IN5` startup failures in the
  pairwise matrix and their replays remain documented.
- Full MVS transition and raster qualification is still open; the stricter
  runner does not silently waive historical visual errors.

The [development roadmap](docs/SUITE.md) lists the remaining scenarios and corrections.

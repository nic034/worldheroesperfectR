# NeoSD standard / AES hardware follow-up — 20 December 2026

**Status: awaiting tester feedback.** The contact intends to test the corrected
image; no hardware PASS is recorded yet.

## Pinned version

| Item | Reference |
|---|---|
| ROM/IPS release | [31654ca](https://github.com/nic034/worldheroesperfectR/commit/31654ca) |
| Transition matrix and export checks | [b0f6018](https://github.com/nic034/worldheroesperfectR/commit/b0f6018f2160f3210067af53183320d2403e869b) |
| Original dated C32 test export | WHPR_NeoSD_C32_2026-12-20_18-52-57.neo |
| Later dated C32 export | WHPR_NeoSD_C32_2026-12-20_19-16-07.neo |
| Both exports | 84,283,392 bytes; byte-identical by direct comparison |
| C32 SHA-256 | `46f9fbfbefee80ae6ca11b635b5a8a8b6d82d32d16f7f10a80f28764d260458e` |
| IPS kit SHA-256 | `1f7f5ef348b357ba79c8cdeb55c9d23ca83ec4d081f12bf25f7b1cccbdba6439` |

Both dated references use CET (Europe/Paris). Keep the already flashed 18:52:57
image if its hash matches. The 19:16:07 file is not a newer binary. ROM images
are not committed; the [patch kit](../patches/README.md) rebuilds the reference.

## Physical acceptance checklist

Record the actual NeoSD model and firmware, AES board/BIOS and region,
game-speed choice, player/opponent, arena, match number and result. Test with
the corrected image above. Do not count MAME replays as physical passes.

| Scenario | Standard | Turbo |
|---|---|---|
| Janne: natural solo Death Match through the final fight, ending, credits and game over | Pending | Pending |
| Fuuma: natural solo Death Match through the final fight, ending, credits and game over | Pending | Pending |
| Leave Exploding Spike (mine ropes, 0x17) and load the next arena, including after several consecutive matches | Pending | Pending |
| Reported Janne/Rasputin → Erick announcement and following arena, if encountered | Pending | Pending |
| Zeus/Janne presentation before arena entry, if encountered | Pending | Pending |
| Switch speed/mode on a new session and check title return and Continue | Pending | Pending |

Pass requires no unexpected reset or hang at results, next-fighter presentation,
stage load or active combat. Also report floor/background corruption, missing
audio, abnormal slowdown, and any abnormal raster effects. For a failure,
capture video if possible, with arena and both fighters; record whether the
title or BIOS reappears. A reported pairing not encountered remains untested.

## Bench results already recorded

- [Reboot negative controls and Janne/Fuuma replay](RASTER_TRANSITION_JANNE_FUUMA_2026-12-20.md).
- [Complete directed AES transition matrix and export checks](DEATHMATCH_TRANSITION_MATRIX_2026-12-20.md): 256/256 accelerated transitions; 54/54 targeted MVS transitions with no CPU exception/reset. Two historical MVS one-frame floor offsets remain open.
- Standard NEO, C32 NEO, MAME, Darksoft and BackBit export data passed checks.
  Real cartridge and FPGA/core execution is not inferred from byte checks.

Update this page, the [roadmap](SUITE.md) and [revision log](../CHANGELOG.md)
when the contact supplies results. Do not advance the binary release identifier
for a documentation-only change.

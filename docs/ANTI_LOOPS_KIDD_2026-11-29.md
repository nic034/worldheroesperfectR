# Targeted anti-loop fixes — Captain Kidd hop (2026-11-29)

## Reproduction and correction

Reference build aa5f8ec, MAME 0.276, Captain Kidd (ID 11) vs crouching Ryofu (ID 16), down-back after first impact, selection fixture only. The state-driven probe pulses crouching A+B, down-back+ABC during the attack, and A+B during the hop. No life, hitstun or movement injection. Deathmatch ring fixture uses the established stage override.

Attack 0x050D (state 0x72) hit at t=190, then every 38 frames through t=798: 17 damage events without leaving reaction state 0xB2. The hop transitions from 0x92 into landing state 0x93. The observed animation pointer was 0xAF8DE, whose FFFE command repeats the landing animation using the count in its next byte at 0xAF8E0 (interpreter 0x15704). Changing the airborne duration at 0xAF8A8 did not fix the loop and was rejected.

The guarded builder changes 0705 to 0C05 at 0xAF8E0: five extra landing frames. The takeoff script and attack, damage and collision tables are unchanged. Landing displacement may differ due to the extended phase. Two and three extra frames still allowed continuous looping. Four worked at ABC_DELAY=16, but ABC_DELAY=15 yielded ten damage events, so four was rejected. Five passed the tested early inputs and platform/mode cases; six also passed a limited trial but was not chosen.

## Results

Each run recorded 899 frame-end samples. Counts below are samples with defender damage/guard flags 0x40/0x80, rather than the damage-only tap's guard counter.

| Platform / mode | ABC_DELAY | Old damage / guard flags | New damage / guard flags |
|---|---:|---:|---:|
| AES Asia NORMAL | 16 | 17 / 1 | 1 / 1 |
| AES Asia NORMAL | 15 | not paired | 1 / 1 |
| AES Asia NORMAL | 14 | not paired | 1 / 2 |
| AES Asia NORMAL | 0 | not paired | 1 / 1 |
| AES Asia DM (ring) | 14 | not paired | 1 / 2 |
| MVS Europe DM (ring) | 14 | not paired | 1 / 2 |
| MVS Europe NORMAL | 14 | not paired | 1 / 2 |

Reference AES/MVS DM delay 16: 17 damage flags and one later guard flag. First-hit life loss remains 17 NORMAL / 11 DM in the selected candidate. Guard returns after the first hit in all seven selected candidate tests. This demonstrates a correction of the tested crouching-HP loop, not every hop route, standing HK, side, character matchup or legitimate combo link.

## Other investigations

Jack vs initially standing Ryofu: first damage event then 17 guard-flag samples on the previously fixed build. Ryoko dash crouching MP (0x04BD/04BE) and dash HK (0x04BA) were guardable in these input sequences. Hanzou dash HP 0x00CC and directional ABC state 0x93 were observed; a second HP was guardable in the two-frame dash and buffered trials. NEO-DIO QCF weak kick (0x08A3/04/05) produced three damage and 18 guard-flag samples; a gap followed the multi-hit move. Muscle Power charge/normal trial recorded one damage event and five guard samples but did not establish the exact Lariat loop. No code changes to these four fighters. Community reference: https://archive.supercombo.gg/t/world-heroes-perfect-join-srksnk-on-efnet-frame-data-for-almost-half-the-cast/35149

## Reproduction

Use tools/mame/frame_probe.lua with the standard drive.lua autoboot driver. Set OUT to an existing empty directory, WHPR_CHAR=11 WHPR_TARGET=16 WHPR_STYLE=kidd_pulse WHPR_PERIOD=20 WHPR_DUCK=1 ESCAPE=1 ABC_DELAY=16. Use WHPR_MODE=dm STAGE=1b for DM. Check FIGHT and LOOP_RESULT, 899 rows, first attack 050D and states 92/93, then count defender flags and verify recovery. The probe additionally logs animation pointers from frames 185–240.

## Build

Complete source build with the current title resources: all 24 decompressed ROM components match the tested five-frame candidate exactly; only P1 changed versus aa5f8ec. MAME software audit PASS. normal and normal_match passed; initial deathmatch regression did not reach mode select, then passed on retry with the reference BIOS directory. Retain both logs; the failure cause was not conclusively established. Full 38-scenario regression and physical console validation remain open. The 19 regenerated IPS patches reconstruct all 24 components byte for byte through the existing CLI patcher.

ROM ZIP SHA-256: b5abea958f10c1a1649d6d998b9615770a3b0ed281b47b29579a18fdd60c1b8e
IPS ZIP SHA-256: f7408ed69ffefa0233a9296637473b023476e8a86ed106a44e9008450abe09ee

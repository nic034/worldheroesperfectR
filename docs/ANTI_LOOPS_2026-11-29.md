# Targeted anti-loop fixes — Jack dash LK (2026-11-29)

## Policy
Change only the move, recovery, pushback, hitstun or cancel window implicated by a reproduced loop. Do not add a universal combo counter limit. Preserve legitimate sequences where possible; each change must have before/after traces, an attempted defensive input, and regression tests.

## Identity correction
Earlier exploratory drivers used incorrect character IDs. Screenshots of the active fighters established Hanzou=2, Muscle Power=3, Ryoko=10, Captain Kidd=11, Jack=15, NEO-DIO=18. Discard measurements that used the wrong ID.

## Jack
The earlier WHP R build (96ea5a8) exhibits a repeated dash LK (attack 0x072E, state 0x4F). In the corner against crouching Ryofu (ID 16), with down-back held after the first impact, 13 consecutive hits occur at intervals of 20 frames (t=198 through 438), without recovery from reaction state 0xB0. The full 899 recorded frame window contains 27 damage-flag frames and zero guard-flag frames.

The stock animation pointer at CPU address 0x62A68 is 0xC4C8A. The active phase at 0xC4CB6 specifies attack 0x072E. The unique final recovery phase at 0xC4CFA has duration word 0x0001 at 0xC4D0E. Change only that word to 0x0005; guarded by the original pointer and exact animation bytes in mkp.py. No changes to global hitstun, damage, active frames, collision data, RAM, or P2. Trial values 4, 5 and 9 were tested; value 5 was chosen as a conservative four-frame extension, preserving the full recovery phase rather than relying on the earlier normal-attack transition observed with value 4. This is a targeted balancing change, not a proof of a globally optimal value.

| Platform / mode | Input period | Damage-flag frames (old/new) | Guard-flag frames (old/new) |
|---|---:|---:|---:|
| AES Asia NORMAL | 20 | 27 / 1 | 0 / 17 |
| AES Asia DM | 20 | 27 / 1 | 0 / 17 |
| MVS Europe DM, ring fixture | 20 | 27 / 1 | 0 / 17 |
| MVS Europe NORMAL | 20 | not measured / 1 | not measured / 17 |
| AES Asia NORMAL | 16 | not measured / 1 | not measured / 21 |
| AES Asia NORMAL | 18 | not measured / 1 | not measured / 19 |
| AES Asia NORMAL | 22 | not measured / 1 | not measured / 26 |
| AES Asia NORMAL | 24 | not measured / 1 | not measured / 29 |

Each run records 899 frame-end samples. At t=198 the first hit still deals 11 life points in NORMAL, 7 in DM. At t=219 the victim exits hitstun on the candidate. The subsequent attempted dash LK at t=238 is blocked (flag 0x80); life is unchanged. Flags were counted in frames.csv, not the damage-only tap's guard counter. Character selection uses a controlled write tap; movement and attacks use input ports. No hitstun or life injection. MVS DM initial natural-stage run was affected by saw hazards; the paired replay uses the existing stage test override (0x1B) to isolate the attack. This is not a full matchup matrix or proof against every possible input sequence.

## Build and distribution
Full reconstruction from the source builder completed; the 24 components match the tested candidate byte for byte, with only P1 changed versus 96ea5a8. MAME 0.276 software audit passed. normal, deathmatch and normal_match regression scenarios passed. The regenerated 19-IPS bundle reconstructs all 24 components exactly through the existing patcher CLI. ROM ZIP SHA-256: 222f6e10d6a873876036959d79c63b4d09661f8672efad59353e75b455dd7f1e. IPS ZIP SHA-256: e9455a08a956ceef9e75394628962113305cd7596f2e567ccd9373f075ae6d51.

## Reproduce
Use tools/mame/frame_probe.lua with drive.lua, OUT set to an existing empty directory, WHPR_CHAR=15 WHPR_TARGET=16 WHPR_STYLE=jack WHPR_PERIOD=20 WHPR_DUCK=1 ESCAPE=1. Use official Asia AES or Euro MVS BIOS. Set WHPR_MODE=dm for Deathmatch, STAGE=1b for the controlled MVS ring test. The default character IDs in the historical probe are not valid for Jack; explicitly supply them. Observe frames.csv and log; require FIGHT and LOOP_RESULT, 899 samples, first attack 0x072E, then count 0x40 and 0x80 in flags2 and inspect the reaction-state transitions. A lack of hits alone is not a passing test.

## Remaining
Hanzou's dash HK 0x00CF and directional ABC state 0x93 were observed, but the tested follow-ups were guardable. Ryoko's dash crouching MP state 0x5F with 0x04BD/0x04BE was identified; tested sequences did not establish the exact reported infinite. Kidd's attack 0x0503 was observed, but the repeated hop sequence has not been reproduced. Muscle Power and NEO-DIO still require dedicated move identification and input traces. No changes to these five characters have been applied. Test Jack against additional standing/crouching opponents, P2, fastest legal input timing, distinct legitimate combo links, full regression and physical consoles before claiming complete balance.

Community reference: https://archive.supercombo.gg/t/world-heroes-perfect-join-srksnk-on-efnet-frame-data-for-almost-half-the-cast/35149

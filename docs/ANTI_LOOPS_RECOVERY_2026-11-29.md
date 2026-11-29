# Individual recovery adjustments — Muscle Power, NEO-DIO and Ryoko (2026-11-29)

Reference: 857e7e9 (Hanzou fix), ZIP SHA-256 9bffd7d94cfe47356e1c0a20fc5c230b6e8daeb12af8593feb47cc5b1c012b2a. MAME 0.276, AES Asia and MVS Europe. Fighter selection fixture uses the existing write tap; combat uses actual input ports. No hitstun, life or position injection. Controlled DM tests use the existing ring-stage fixture.

## Muscle Power (ID 3) — confirmed Lariat loop

Attack 0x0110, state 0x100, followed by crouching attacks 0x010E and 0x011D. With down-back held by the defender (Ryofu ID 16) after the first hit, the reference hits at t=341,384,406,424,465,488,506,547,569,587,628,650,668,709,732,750 and a subsequent KO-state damage event t=791. The defender does not leave the hit reaction during the loop. In NORMAL there are 17 damage-flag samples (including KO-state event), zero guard flags; DM reference 19 damage flags, zero guards. Increasing the final recovery duration at 0x82944 by 4 or 6 did not change the loop: that phase is reached too late. A more effective point is the first post-hit phase at 0x82916, before the transition back to a normal attack. Original duration 5, candidate 9. +2 still permitted seven damage flags; +3 permitted four, +4 selected after observing one damage flag and 18 guard flags. +5 and +6 also passed a limited trial. Do not claim global minimality.

| Mode / platform | Reference damage / guard flags | Candidate damage / guard flags |
|---|---:|---:|
| AES NORMAL | 17 / 0 | 1 / 18 |
| AES DM ring | 19 / 0 | 1 / 18 |
| MVS NORMAL | Not paired | 1 / 18 |
| MVS DM ring | Not paired | 1 / 18 |
| AES NORMAL, earlier inputs | Not paired | 1 / 18 |

All complete trials have 899 samples. First-hit life loss remains 28 NORMAL and 17 DM. The next attacks are guardable (guard chip still takes life). Ryoko matchup also recorded two damage and 14 guard samples, but initial Lariat missed, so that trial does not qualify its loop. Full roster and P2 testing remain open.

## NEO-DIO (ID 18) — inter-hop aerial HK lock

Sonic Saver 0x08A0/1/2 and Ground Saver 0x08A3/4/5 each produce a natural three-hit sequence then guard; no rush or throw properties changed. The Japanese community identifies the ABC short hop plus multi-hit jumping HK as the primary infinite route. Using forward short hop state 0x92 and jumping HK state 0x8E, alternate delay 7 then 0 between hops: reference damage events at t=204,215,226,253,264,275,286, all in the same continuous hit-reaction chain. This is seven linked impacts over two hops, not a demonstrated infinite until KO.

The targeted landing-state operand in the aerial HK script at CPU address 0xD5E5C changes 0x19 to 0x1A. These are existing stock NEO-DIO landing scripts at 0xD44B2/0xD44EE. The selected script lengthens recovery; measured second-hop landing transition and timing differ while initial attack timing/damage/trajectory remain intact. It affects aerial HK after ordinary jumps as well as the ABC short hop. No changes to active attack scripts or collision boxes.

| Mode / platform | Reference damage / guard flags | Candidate damage / guard flags |
|---|---:|---:|
| AES NORMAL alternating 7/0 | 7 / 34 | 3 / 34 |
| AES DM ring | Not paired | 3 / 34 |
| MVS NORMAL | Not paired | 3 / 34 |
| MVS DM ring | 7 / 34 | 3 / 34 |
| AES NORMAL early HK (single hop) | 4 / 39 | 4 / 36 |

First three impacts retain 23+7+11 NORMAL, 14+4+7 DM. Single-hop four-hit sequence preserves all four damage events (23+7+11+4 NORMAL). The next hop is defendable. The tested continuous inter-hop chain is broken, not proof against all timings or a universal infinite. The special throw-to-Super route is still open; do not change rushes or normal attacks without evidence.

## Ryoko (ID 10) — provisional recovery adjustment

The [follow-up validation](ANTI_LOOPS_RYOKO_2026-11-29.md) reproduces the infinite to KO and confirms the adjustment described here.

Community sources explicitly describe a repeated dashing crouching MP infinite. Despite buffered trials, varying approach distance, dash timing and targets (Kidd, Ryofu, Jack, Muscle Power), the exact infinite was not reproduced in this bank of tests. The confirmed script state 0x5F has two impacts 0x04BD and 0x04BE. The last animation phase at 0xA93BE has duration 0; set it to 4. No damage, hitstun, hitbox, dash HK or global mechanic changes. This is a requested, provisional targeted balance adjustment included in the default build, not a verified elimination of the infinite.

Reference vs crouching Kidd: t=199/221 hits (10+4 NORMAL), victim leaves stun at t=242; next attempted dash MP at t=246 is guarded. Candidate: same t=199/221 hits, next dash hit at t=250 is guarded. Thus four additional recovery frames increase the observed defensive gap from four to eight frames. All four AES/MVS mode tests preserve both initial impacts (6+2 DM). Early attack buffering additionally links ordinary crouching MP 0x04A5 at t=238 for three total damage events on both reference and candidate; its timing and damage are unchanged. This demonstrates that this particular legitimate link survives, not that all combos survive. Ryoko dash HK trials remained defendable without changes. Further input/spacing search and exact reproduction are mandatory before marking this bug fixed.

## Final build and regression

All three adjustments are included in the current default build. Only 090-p1.p1 differs from reference; full source rebuild matches the combined tested candidate in all 24 components. MAME software audit PASS and normal, deathmatch, normal_match regression 3/3 PASS. Three further frame-probe sessions on the exact combined ZIP give Muscle 1 damage /18 guard flags, NEO-DIO 3/34 and Ryoko 3/23 (legitimate ordinary MP link). A total of 65 complete sessions (58,435 samples), plus two non-starting attempts excluded from gameplay qualification, are archived with exploratory and rejected variants. Counts are frame-end samples, not the damage tap's guard count; chip damage is not a successful unguarded hit.

ROM ZIP 19,653,333 bytes; SHA-256 eed534050114d972df838ac982aa46bb1fa00f4e86fcd3f2ce51f0fa1f471bc3
IPS ZIP SHA-256 e61a496946f733af87e4685f433173e786152aec658fc6214fd8f8f67863175d
19 IPS, CLI reconstruction PASS, 24 decompressed components and XML identical to final build. The new pack and diagnostic archive are local deliverables, not uploaded binaries.

## Replay

Run tools/mame/frame_probe.lua with drive.lua, OUT=<existing empty directory>, WHPR_PERIOD=20, ESCAPE=1. Explicitly set character IDs. DM: WHPR_MODE=dm STAGE=1b. 
- Muscle: WHPR_CHAR=3 WHPR_TARGET=16 WHPR_STYLE=muscle_chain WHPR_DUCK=1 BACK_TIME=142 RECHARGE=12 BUFFER_CHARGE=1.
- NEO-DIO: WHPR_CHAR=18 WHPR_TARGET=16 WHPR_STYLE=dio_hop_loop WHPR_DUCK=0 HOP_DELAY=7 EVEN_DELAY=0. For single-hop multi-hit use HOP_DELAY=0 and omit EVEN_DELAY.
- Ryoko: WHPR_CHAR=10 WHPR_TARGET=11 WHPR_STYLE=ryoko_timed WHPR_DUCK=1 BUFFER=0 DASH_WAIT=0. For three-hit link use WHPR_STYLE=ryoko_tuned FIRST=1 EARLY_ATTACK=1.
Check FIGHT and LOOP_RESULT, actual attack IDs and reaction/guard flags, not merely attack counts. Hanzou HP supplementary check recorded 2 reference and 1 candidate damage flags; no new Hanzou code. All matchup, P2, full 38-scenario regression and physical console qualification remain open.

References:
- https://w.atwiki.jp/gcmatome/pages/6368.html
- https://supercombo.gg/2021/10/15/numbah-one-exploring-world-heroes-perfect-with-funkdoc-keits-and-tuskdon-by-jason-moses/
- https://archive.supercombo.gg/t/world-heroes-perfect-join-srksnk-on-efnet-frame-data-for-almost-half-the-cast/35149
- https://strategywiki.org/wiki/World_Heroes_Perfect/Moves


# Captain Kidd standing HK — extended anti-loop qualification (2026-11-29)

ROM reference before Kidd fix: aa5f8ec, ZIP SHA-256 222f6e10d6a873876036959d79c63b4d09661f8672efad59353e75b455dd7f1e.
Current ROM d576803, ZIP SHA-256 b5abea958f10c1a1649d6d998b9615770a3b0ed281b47b29579a18fdd60c1b8e. No ROM bytes changed in this qualification.

## Standing HK
Kidd ID 11 versus standing Ryofu ID 16, attack 0x0509, state 0x54. The old driver forced crouch during escape and attempted to press down/back simultaneously with ABC. This triggered the neutral taunt 0x90, not the hop; those four exploratory runs are excluded. The corrected driver holds down-back after the first impact, then pulses ABC at ABC_DELAY=14. It also respects WHPR_DUCK=0 for the defender.

On the old ROM the attack hits at t=192, 230, 268, 306, 344, then again after a gap (467, 505, 543, 581, 619, 657). The first five hits form a continuous reaction-state 0xA2 chain, and the later chain ends in KO. Holding back or up after the first hit did not break the first chain. On the new ROM the same hop reaches landing state 0x93 for 14 sampled frames instead of 9. First hit remains 34 damage in NORMAL (192->158). At t=233 the victim leaves 0xA2 and enters 0x30 with back held. Subsequent attacks miss rather than producing a guard flag; do not mislabel misses as confirmed blocks. With up held the victim enters jump state 0x10 at t=233 and leaves ground before the next hit at t=237. This verifies action recovery, not merely absence of damage. The later jump trial hits are separated by recovery, not a continuous stun loop.

| Scenario | Damage-flag frames | Hop observed | Outcome |
|---|---:|---|---|
| AES Asia NORMAL reference, back held | 11 | Yes | Repeated continuous stun chains, KO |
| AES Asia NORMAL current, back held | 1 | Yes | Leaves stun t=233 |
| AES Asia NORMAL current, ABC_DELAY=0 | 1 | Yes | Leaves stun t=233 |
| MVS Europe NORMAL current | 1 | Yes | Leaves stun t=233 |
| AES Asia DM current, ring fixture | 1 | Yes | Leaves stun t=233 |
| MVS Europe DM current, ring fixture | 1 | Yes | Leaves stun t=233 |
| AES Asia NORMAL reference, up held | 11 | Yes | No jump during first chain |
| AES Asia NORMAL current, up held | 6 | Yes | Jump t=233, first air hit t=237 |

Each session has 899 frame-end samples. The five extra recovery frames from the existing crouching HP fix also break the tested standing HK loop. No additional balance change. Other opponents, P2, legitimate combo routes and hardware remain open.

## Additional diagnostics
- Hanzou dash HP 0x00CC: neutral ABC state 0x90 and directional ABC state 0x93 observed; versus standing Ryofu, crouching Ryofu and crouching Brocken, each selected trial had one damage-flag sample and 12 guard-flag samples. The reported near-infinite is not reproduced in these trials.
- Ryoko dash crouching MP 0x04BD/04BE versus Kidd: three trials each recorded two damage flags followed by 26, 28 and 26 guard flags. Dash HK versus Muscle Power: one damage and 14 guard flags. Not a proof that other timings cannot loop.
- Muscle Power charge diagnostic: 132-frame cycle (down-back, crouching kicks and forward weak kick). One damage flag and five guard flags. The reported Lariat loop is not established; do not patch the observed 0x0110 without confirming the exact special move.
- NEO-DIO unchanged from prior investigation.

## Replay
Use tools/mame/frame_probe.lua and drive.lua with WHPR_CHAR=11 WHPR_TARGET=16 WHPR_STYLE=kidd_hk WHPR_PERIOD=20 WHPR_DUCK=0 ESCAPE=1 ABC_DELAY=14. Use ESCAPE_JUMP=1 for up instead of back, WHPR_MODE=dm STAGE=1b for the controlled DM arena, OUT=<new directory>. Character selection uses a write tap; combat uses input ports. No life or hitstun injection. Log FIGHT, attack code 0509, actual hop states 92/93, 899 samples and victim reaction state/position. Reject runs that enter only taunt state 90. 

Historical community evidence: https://supercombo.gg/2021/10/15/numbah-one-exploring-world-heroes-perfect-with-funkdoc-keits-and-tuskdon-by-jason-moses/ and https://archive.supercombo.gg/t/world-heroes-perfect-join-srksnk-on-efnet-frame-data-for-almost-half-the-cast/35149. Move command reference: https://gamefaqs.gamespot.com/arcade/583656-world-heroes-perfect/faqs/46646. These references guide reproduction, not proof of a successful fix.

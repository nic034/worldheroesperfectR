# Targeted anti-loop fixes — Hanzou grounded ABC (2026-11-29)

## Reproduction

Reference ROM: d576803/42e0730, ZIP SHA-256 b5abea958f10c1a1649d6d998b9615770a3b0ed281b47b29579a18fdd60c1b8e. MAME 0.276, Hanzou ID 2 vs crouching Ryofu ID 16. Fighter selection fixture only; movement, attack and defense via input ports. No life, stun or position injection. DM ring tests use the established stage override.

State-driven dash HK (attack 0x00CF, state 0x57), cancel into ABC and resume dash six frames after entering dash state. With the defender holding down-back after the first hit, the reference yields impacts at t=207,243,279,315,351 without leaving reaction state 0xB2, then a dizzy and another chain. Thirteen damage-flag samples over 899 samples in NORMAL (including later hits after dizzy), fourteen in MVS DM. It is a near-infinite/dizzy loop, not an uninterrupted 13-hit stun chain. Neutral, forward, down and back ABC reproduce the same pattern in AES NORMAL.

## Fix

Hanzou's grounded ABC states 0x8F–0x94 point to four scripts 0x79440, 0x79470, 0x794A0 and 0x794D2. The first phase duration word at each script +18 is 8; increase to 12. The builder guards the original pointer table, commands and duration. This delays the next dash cancel in the tested sequences by four frames. It affects all four grounded poses, including when not used in a combo. Aerial scripts and other fighters are unchanged; no global combo limit, hitstun, attack damage or hitbox change.

Five extra frames worked in exploratory trials. Three extra frames allowed two continuous hits at DASH_WAIT=4. Four were selected as a conservative small adjustment rather than a proof of an optimal minimum. At DASH_WAIT=3 ABC_DELAY=0 the selected build also allows two continuous HK hits, then guard; this short sequence is intentionally not prohibited.

| Candidate / reference | Scenario | Damage flags | Guard flags |
|---|---|---:|---:|
| Reference | AES NORMAL forward/neutral/back/down, wait 6 (each) | 13 | 0 |
| +4 | AES NORMAL forward/neutral/back/down, wait 6 (each) | 1 | 11 |
| +4 | AES NORMAL wait 4 | 1 | 11 |
| +4 | AES NORMAL wait 5, delay 0 | 1 | 11 |
| +4 | AES NORMAL wait 3, delay 0 | 2 | 11 |
| +4 | AES DM ring, wait 6 | 1 | 11 |
| Reference | MVS DM ring, wait 6 | 14 | 0 |
| +4 | MVS DM ring, wait 6 | 1 | 11 |
| +4 | MVS NORMAL, wait 6 | 1 | 11 |
| +4 | AES NORMAL up held, wait 6 | 9 | 0 |

Each run has 899 frame-end samples; counts are flags2 & 0xC0, not just the damage tap. At t=207 first-hit loss is 28 NORMAL / 17 DM before and after. In the main candidate trace the next strike at t=247 has guard flag 0x80 and defender state 0x38. With up held, the victim enters jump state 0x10 at t=247 but is hit on that same frame, so this is not proof of a successful jump escape. Holding down-back demonstrably defends. The full matchup matrix, both player sides, standing/crouching variants, HP-specific near-infinite and legitimate ABC combo routes remain to be qualified.

## Other diagnostics

- Muscle Power weak Muscle Bomber: state 0x100, attack 0x0110, confirmed by animation pointer 0x828C8 and actual charge-input trials (periods 150/220). Each produced one damage sample followed by three/two guard samples. The exact crouching kick Lariat loop remains unconfirmed; no ROM change. A historical WH1 semi-infinite is not evidence of the same bug in Perfect.
- Ryoko against Kidd: buffered dash crouching MP 0x04BD/04BE, three crouching-defense trials (buffer 10, 12, approach delay 30) each produced two damage and 28 guard samples. Earliest tested next impact t=246 after victim leaves stun at t=242. Standing back alone loses to the low attack (30 damage samples), but this is not an inescapable combo; crouching guard works. No change.
- NEO-DIO unchanged. Previous tests did not reproduce the alleged continuous loop.

## Build and distribution

Full source reconstruction passed using the existing current title assets. All 24 ROM components are byte-identical to the tested +4 candidate. Only P1 differs from the previous build. MAME software audit PASS; normal, deathmatch, normal_match regression tests 3/3 PASS. IPS regeneration and application through the existing CLI patcher verified all 24 components byte for byte and identical XML. 33 frame-probe sessions (29,667 samples total) are archived locally, including exploratory and rejected candidates; do not count all as successful fixes.

ROM ZIP: 19,653,328 bytes, SHA-256 9bffd7d94cfe47356e1c0a20fc5c230b6e8daeb12af8593feb47cc5b1c012b2a
IPS ZIP SHA-256: 1771ff71d163a962e05d3e9ef74bb9666e5eb65df83235131f31fdf4b3eddcf5

## Replay

Use tools/mame/frame_probe.lua and drive.lua with OUT=<existing empty directory>, WHPR_CHAR=2 WHPR_TARGET=16 WHPR_STYLE=hanzou_buffer WHPR_PERIOD=20 WHPR_DUCK=1 ESCAPE=1 HK=1 DASH_WAIT=6. ABC_DIR=forward/neutral/down/back; default forward. ABC_DELAY=0 for earliest tested input. WHPR_MODE=dm STAGE=1b for controlled DM. Require FIGHT, LOOP_RESULT and 899 samples, actual attack 00CF, the ABC state and guard/reaction transitions. For Muscle Power use WHPR_CHAR=3 WHPR_STYLE=muscle_isolate WHPR_PERIOD=150; Ryoko WHPR_CHAR=10 WHPR_TARGET=11 WHPR_STYLE=ryoko_buffer BUFFER=10.

References:
- https://supercombo.gg/2021/10/15/numbah-one-exploring-world-heroes-perfect-with-funkdoc-keits-and-tuskdon-by-jason-moses/
- https://archive.supercombo.gg/t/world-heroes-perfect-join-srksnk-on-efnet-frame-data-for-almost-half-the-cast/35149
- https://archive.supercombo.gg/t/world-heroes-gorgeous/30595?page=3
- https://gamefaqs.gamespot.com/arcade/583656-world-heroes-perfect/faqs/1175

Full regression, hardware, additional matchup and legitimate combo qualification remain open.

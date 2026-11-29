# Documented infinite combos, mirrored MVS replays

MAME 0.276, MVS Europe, NORMAL mode and human-controlled players. The test fixture selects the fighters. Every combat action uses controller inputs. Each completed trace contains 899 frames. CSV suffixes 1 and 2 refer to the attacker and defender, respectively.

| Input | Git revision | `whpdm.zip` SHA-256 |
|---|---|---|
| Reference | `857e7e9` | `9bffd7d94cfe47356e1c0a20fc5c230b6e8daeb12af8593feb47cc5b1c012b2a` |
| Current build | `bd43d5d` | `eed534050114d972df838ac982aa46bb1fa00f4e86fcd3f2ce51f0fa1f471bc3` |

| Replay | Reference hit / guard events | Current hit / guard events | Result on both sides |
|---|---:|---:|---|
| NEO-DIO short hop + aerial HK vs Ryofu | 31 / 0 | 4 / 36 | The first hop retains four hits. The defender guards the next hop. |
| Muscle Power weak Lariat loop vs Ryofu | 17 / 0 | 1 / 18 | The first Lariat still deals 28 damage. The next crouching attack is guarded. |
| Ryoko dash crouching MP repeat vs Kidd | 2 / 28 | 2 / 26 | The next dash MP reaches Kidd four frames later. Kidd guards it on both builds. |
| Ryoko dash crouching MP into ordinary crouching MP vs Kidd | 3 / 24 | 3 / 23 | All three hits retain their frame and damage. |

## NEO-DIO

Use forward ABC to short-hop, then HK five frames after the first hop starts and one frame after subsequent hops. Pulse ABC for two frames with one frame released. Ryofu holds back after the first hit. The reference enters reaction state `0xA6` after the impact at frame 204 and stays there until KO at frame 684. First-hop events occur at frames 204, 215, 226 and 237, with the same attack IDs and damage on both builds. The current build allows Ryofu to leave hit reaction before the first relaunch hit, which he guards at frame 272. This extends the earlier seven-hit test to a continuous loop ending in KO.

## Muscle Power

The reference repeats weak Lariat `0x0110`, crouching LK `0x010E` and crouching MK `0x011D`. Ryofu uses down-back. After the first hit at frame 341 he remains in the `0xB0`–`0xB2` reaction states until KO. One of the 17 flags is a post-KO event. On the current build the attempted crouching LK is guarded at frame 388.

The separate Dropkick loop in KYSG's PlayStation 2 recording shows repeated whiffed crossovers over crouching Ryofu around 4:19–4:23. The [cartridge follow-up](ANTI_LOOPS_DROPKICK_2026-11-29.md) verifies the known sweep-to-crossover sequence and reports which opponent states allowed a crossover without contact.

## Ryoko

The pulsed MP replay in the [follow-up report](ANTI_LOOPS_RYOKO_2026-11-29.md) reproduces the infinite on the cartridge and verifies the recovery fix. The held-button tests below are preserved as non-regression controls.

The tournament recording shows Sekido using repeated crouching MP against Kidd in the corner. The MVS Europe reference uses the same stage and characters when testing Ryoko in P2. In the paired tests the reference dash attack hits at frames 199 and 221. Kidd leaves hit reaction at frame 242 and guards the second dash at 246, or 250 on the current build. The separate ordinary crouching MP `0x04A5` still links at frame 238. The reference and current build both retain the resulting 17 damage. The stock MVS game also permits guard on the tested follow-up. The four-frame adjustment remains provisional pending a working replay of the documented infinite.

## Reproduction

Run from the repository root. The two ROM directories each need their matching `whpdm.zip` and `neogeo.xml`. Provide the Neo Geo system BIOS in the BIOS directory and choose a new output directory.

```sh
python3 tools/mame/test_anti_loops.py \
  --mame /path/to/mame \
  --reference /path/to/reference \
  --candidate /path/to/current \
  --bios /path/to/bios \
  --output /path/to/new-trace-directory
```

Eight comparisons passed. One attempt stopped before the fight started. The automatic retry produced a complete trace. MAME's software audit passed for the exact current build. This test update uses the existing gameplay build.

- [Earlier AES/MVS and Deathmatch qualification](ANTI_LOOPS_RECOVERY_2026-11-29.md)
- [SuperCombo on Ryoko's documented infinite and the Tachikawa match](https://supercombo.gg/2021/10/15/numbah-one-exploring-world-heroes-perfect-with-funkdoc-keits-and-tuskdon-by-jason-moses/)
- [KYSG's original PlayStation 2 recording](https://www.nicovideo.jp/watch/sm14055524)
- [Original Tachikawa tournament recording](https://www.nicovideo.jp/watch/sm16396595)

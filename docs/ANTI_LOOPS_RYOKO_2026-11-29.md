# Ryoko dash crouching MP infinite

The original cartridge repeats attacks `0x04BD` and `0x04BE` to KO against Captain Kidd holding down-back. After the first impact Kidd alternates between reaction states `0xA5` and `0xA1` without interruption. The four-frame adjustment at CPU address `0x0A93BE` in the current build preserves both hits of the first dash MP. Kidd blocks the first impact of the next dash MP. The two compared WHP R binaries are the same as those listed in the [mirrored MVS report](ANTI_LOOPS_SIDES_2026-11-29.md).

The key input is a new B press on alternate frames during forward dash with Down held. This reaches dash crouching MP directly from early dash. Holding B through dash startup gave the slower, already defendable follow-up in the previous test. The replay walks Kidd into a corner first, brings Ryoko into range, then alternates forward and neutral on each frame when she is outside the dash state. Start continuing guard only after Kidd takes the first hit.

| Replay | First two impacts | Third impact | Reference life at KO |
|---|---|---|---|
| MVS Europe NORMAL, stock cartridge, either side | 10 then 4 damage | Hits during reaction | 58th damage event, including passage through zero at the 57th |
| MVS Europe NORMAL, WHP R reference, either side | Frames 200, 222 | Hits at 242 | Life zero at 1376, KO marker `0xFF` at 1398 |
| MVS Europe NORMAL, current WHP R, either side | Same frames and damage | Guarded at 246 | 178 life at the first guard |
| AES NORMAL, P2, UniBIOS 4.0 | Same frames and damage | Reference hits at 242, current guard at 246 | Reference KO marker at 1398 |
| MVS Europe DEATHMATCH ring, P2 | Frames 200, 222, 6 then 2 damage | Reference hits at 242, current guard at 246 | Reference KO marker at 1586 |

The separate three-hit combo into regular crouching MP `0x04A5` passed the MVS NORMAL regression on both sides. All three damage events occur at the same frames as on the reference. The current build remains byte-for-byte identical to the combined build tested previously.

## Run the test

```sh
python3 tools/mame/test_anti_loops.py \
  --mame /path/to/mame \
  --reference /path/to/reference \
  --candidate /path/to/current \
  --bios /path/to/bios \
  --case ryoko_loop --case ryoko_link \
  --output /path/to/new-trace-directory
```

The loop test compares 1,600 combat frames per recording. It checks an actual KO, continuous hit reaction under down-back on the reference, unchanged opening impacts and the guarded follow-up four frames later on the current build. MAME 0.276 supplies the controller inputs. The fixture selects the fighters and, in the separate Deathmatch test, the ring stage.

- [SuperCombo description of Ryoko's infinite and the Tachikawa match](https://supercombo.gg/2021/10/15/numbah-one-exploring-world-heroes-perfect-with-funkdoc-keits-and-tuskdon-by-jason-moses/)
- [Original Tachikawa match recording](https://www.nicovideo.jp/watch/sm16396595)

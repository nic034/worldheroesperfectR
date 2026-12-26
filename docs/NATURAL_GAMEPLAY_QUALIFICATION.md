# Full-life natural gameplay qualification

**Status: test infrastructure implemented, native MAME gameplay not yet run.**
The December 20 ROM/IPS release remains pinned at `31654ca`. The previous
campaign and outcome matrices accelerate fights using RAM fixtures. Their
successful results cannot be counted as natural matches or full-life campaigns.
This new independent test path exists to close that specific coverage gap.

## What the natural-play gate requires

- Select the requested fighter(s), game mode and speed through native controller
  inputs. Select the opponent through the game's own CPU ladder or the native
  second-player cursor. No forced fighter IDs or stage diagnostic latches.
- Observe two full `0xC0` life bars and the native initial BCD clock (`98/99`
  Normal, `198/199/200` Death Match). Follow every active combat frame until
  the native result marker and validate actual life/timer progress.
- A Normal match requires a native two-round victory (or the established
  one-round solo Zeus stage); Death Match requires its native match result.
  A further full-life fight, genuine Continue prompt, appropriate versus
  result scene, or bank-0 ending must be observed. An entry-only 180-frame
  replay or a round result alone does not qualify a complete match.
- The solo Continue scenario allows a native defeat using passive P1 input,
  requests Continue only after the actual prompt and requires another complete
  match. It never writes life, timer, fall counters, result or bank latches.
- A solo campaign requires at least twelve natural match wins, the actual
  NEO-DIO final victory, native ending, Game Over and stable return to title;
  the Normal campaign must include wins on all twelve regular/boss stages.
  The ending and Game Over phase durations are checked, not the subjective
  correctness of art, dialogue or music.
- Native M68000 exception observation, reset notification, exact input hashes,
  independent per-case output and strict terminal/evidence matching remain
  mandatory. A weak bot, timeout, unconfirmed input or other unfinished route
  is **INCOMPLETE**, not a proven game defect and never a PASS. A native reset,
  exception or contradictory/malformed evidence fails the gate.

The controller uses varied deterministic directional, guard, jump and attack
inputs. It is not a trained fighting-game AI and is not guaranteed to win a
full CPU campaign. The current scripted Continue/campaign scope is solo P1;
versus full matches are supported with native P2 selection. P2 solo campaigns,
versus Continue, every special move or throw, human skill, natural draw/Time
Over/each trap outcome, all arena transitions, and full visual and audio
qualification still need explicit coverage. Do not equate this initial natural
match suite to those specialized acceptance tests. Run the separate strict
[raster and transition gate](MVS_TRANSITION_GATE_2026-12-26.md) as well.

## Planned matrix (not executed coverage)

| Scenario | Requested dimensions | Cases |
| --- | --- | ---: |
| Solo full matches | 19 fighters × AES/MVS × Normal/DM × Standard/Turbo | 152 |
| Versus full matches | 19 × 19 ordered fighter pairs × AES/MVS × Normal/DM × Standard/Turbo | 2,888 |
| Solo natural Continue and another complete match | 19 fighters × AES/MVS × Normal/DM × Standard/Turbo | 152 |
| Natural solo P1 campaigns through ending/title | 19 fighters × AES/MVS × Normal/DM × Standard/Turbo | 152 |
| **Total planned independently selectable cases** | | **3,344** |

Start with a small eight-case smoke matrix, not thousands of jobs. Expand only
after the native observer, menu navigation and actual play results have been
confirmed in MAME. Every run retains PASS/FAIL/INCOMPLETE separately. For cases
where the bot cannot achieve a goal, use improved controller input strategies
or capture a genuine play session rather than inject RAM or relax the gate.

## Run with your own existing generated set

Required: runnable MAME 0.276, your own `neogeo.zip` BIOS, an existing matching
`whpdm.zip` + `neogeo.xml`. Pin the ZIP's exact SHA-256; it must be the standard
layout for standard MVS/AES qualification, not an earlier or C32 file. Each
case starts with a fresh configuration and NVRAM directory, and all input
hashes and observer-script fingerprints are logged.

```sh
python tools/mame/test_natural_gameplay.py \
  --mame /path/to/mame --romset /path/to/current-standard-set \
  --bios-dir /path/to/bios --expected-rom-sha256 YOUR_MATCHING_SHA256 \
  --out /path/to/natural-smoke --fighters 5 --goal match --workers 2
```

The default fighter list runs the 152 solo full-match cells. For the other
goals use a fresh `--out` and `--goal continue` or `--goal campaign` (add
`--fighters 5 7` for a smaller initial run). For full versus coverage add
`--opponents 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 --goal match`;
start with a single ordered pair such as `--fighters 5 --opponents 7` before
scaling. `--frames` and `--timeout` bound emulated time and wall-clock time;
extending a budget cannot transform an incomplete run into a pass.

`gameplay-results.json` gives the planned case count, separate status totals,
exact ROM/XML/BIOS/MAME and script hashes plus individual game trace/log
references. The exit code is zero only when all requested cases pass. Playback
is headless with sound output disabled; this is not an audio or visual review.
No ROMs, BIOS files, generated audio or proprietary game assets are committed.

## Local verification and blocker

- `python tools/mame/test_natural_gameplay_gate.py -v`: **16/16 ROM-free unit
  and Lua-host tests passed**, including both normal rounds, a complete DM
  match and a natural-Continue-shaped fixture in the synthetic host, and
  negative controls for partial life, missing next fight, false campaign
  completion, reset, exception, wrong speed and incomplete play. This is a
  synthetic test of the observer, not live emulated gameplay.
- Previously checked strict transition (19), raster (10) and decor (5)
  observer tests remain independent.
- **Native MAME plays completed in this follow-up: 0.** The current environment
  has the previously restored MAME executable but lacks required shared
  libraries (including `libportaudio.so.2`); the package index did not refresh
  successfully. The exact final standard MAME set is not available locally.
  No natural gameplay pass or game-code fix is asserted until these are supplied.

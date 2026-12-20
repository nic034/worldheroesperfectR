# NeoSD AES Death Match transition regression — Janne and Fuuma

New field report: Janne defeats Rasputin on Exploding Spike (`0x17`) in Standard speed, then the game reboots after announcing Erick. Fuuma also reportedly reboots after several matches, on the same ring. The exact field ROM fingerprint is still unknown.

## Reproduction on MAME 0.276

All four published kits were reconstructed from the user's stock WHP version B; the patched chip sets and C32 exports passed their patcher checks. MAME ELF SHA-256 `b2dc14200a8318a5e123ad58491e68a4473fd14cfafd2e075c40600ad38cdf86`; AES UniBIOS 4.0. The directed fixture selects Janne through the native roster, substitutes only the low three bits of the native ladder index read at `$1105C` (index 2, whose first two opponents are Rasputin and Erick), confirms default Standard speed, and observes the actual stage and fighter IDs. A KO after 120 live frames accelerates the initial comparison; the separate natural control plays with controller inputs only, without modifying life or forcing the result. The next fight must hold 180 live frames and report zero CPU exceptions. The test stops on the first exception; it does not assert a physical reset signal.

| Published ROM | Janne `0x17` to Erick `0x1C` | Classifier before selector 4 → 2 |
|---|---|---|
| `61a2ba2` before residual raster optimization | PASS | `$2F9E3E` |
| `a92e7d9` after optimization | FAIL, illegal instruction PC `$2F7E04` | `$2F7DAE` |
| `4702b48` OilGuard | FAIL, illegal instruction PC `$2F7E04` | `$2F7DAE` |
| `31654ca` corrected kit | PASS, 180 live frames | `$2F9E3E` |

The bad variants log the native vector 4, opcode `$0FFF`. The bank write at PC `$04D5FA` changes selector 4 to selector 2 while a bank-private classifier is still in RAM `$10EB0C`. Local byte comparison confirms 212 changed P2 bytes between `61a2ba2` and `a92e7d9` (136 selector 4, 76 selector 5); fixed P1 and all other chips match. OilGuard to the corrected release changes exactly six bytes of P2 at raw offsets `$3F9796..$3F979B`, in the outgoing-stage hook; separate ending-related P1 changes do not touch this selector path. The current correction restores the native common classifier before bank switching without expanding the P2 hook. No additional ROM change is needed for this reproduced defect.

Additional direct checks:

- **Natural first combat, Janne vs Rasputin:** identical native win at frame 9366 on OilGuard and current kit, no life injection; OilGuard faults after selector 4 → 2 at frame 10413, current kit enters Erick at 10668 and holds 180 live frames with zero exceptions.
- **NeoSD C32:** standard C32 export converted into a MAME software set with a simulated 32 MiB C-ROM alias using the existing C32 bench. OilGuard faults; current C32 passes the same directed Janne transition. This simulates the graphics alias, not physical NeoSD cartridge bus timing.
- **Fuuma:** native ladder index 6 gives Jack on `0x17` and Mudman on `0x16`. Old kit faults when selector 4 → 3; current kit passes. This is a ring/transition reproduction, not proof of the specific unknown original Fuuma opponent order.

## Follow-up: Zeus vs Janne field-video sequence

The supplied field video shows the round bonus on Exploding Spike at 0 s, Zeus's victory quote at about 3 s, Zeus vs Janne at about 11 s, and a blank display before the next arena at about 14 s. The exact preceding opponent, subsequent arena and ROM hash are not established by this video alone. A directed AES C32 replay selects Zeus (17), row 2 Rasputin (6), and uses the existing stage override to select `0x17`. The second opponent is substituted to Janne (5) at the native ladder table read PC `$11068`, and the next bank is directed to stage `0x15`/selector 2. Neither override modifies raster code, and both are identical in the old and corrected runs. First KO is accelerated.

| C32 alias replay | Transition at frame 4589 | Outcome |
|---|---|---|
| `4702b48` | classifier `$2F7DAE`, selector 4 → 2 | FAIL: vector 4, IR `$0FFF`, PC `$2F7E04`, frame 4620 |
| `31654ca` | classifier `$2F9E3E`, selector 4 → 2 | PASS: Zeus/Janne combat at frame 4844, 180 live frames, zero native exceptions |

This reconstructs the filmed pairing and outgoing stage, not the unknown full prior opponent order or physical flash-cartridge reset. To replay, use fighter 17, ladder index 2, first opponent 6, next opponent 5, first stage 17, and `WHPR_ZEUS_JANNE=1` with the directed regression script and C32 alias sets.

## Entire campaigns on the published corrected ROM

Fresh native selection and accelerated 12-win Death Match campaigns on AES, with each KO shortened after 120 live frames, verified the official bench oracle and nonblank ending screenshots:

| Fighter | Wins | Native exceptions | Final sequence |
|---|---:|---:|---|
| Janne (5) | 12/12 | 0 | Ending, credits, Game Over, title |
| Fuuma (7) | 12/12 | 0 | Ending, credits, Game Over, title |

Both routes encountered `0x17` twice. Controller-only full campaign attempts were also run without KO injection, but the automation lost Janne's second match and Fuuma's first. Neither recorded a native exception; these attempts do **not** qualify natural full campaigns. The log fixture increments its win counter before checking the losing side, so its FAIL counter is not the number of wins. The native Janne/Rasputin win above is separately verified by `loser=2`. A human full run and physical NeoSD standard qualification remain open.

The exact current `WHPR_NeoSD_C32.neo` SHA-256 remains `46f9fbfbefee80ae6ca11b635b5a8a8b6d82d32d16f7f10a80f28764d260458e`. The IPS kit SHA-256 remains `1f7f5ef348b357ba79c8cdeb55c9d23ca83ec4d081f12bf25f7b1cccbdba6439`. No new experimental ROM or kit has been published. See [compact evidence](evidence/raster-transition-janne-fuuma-2026-12-20.json).

## Reproduce the directed regression

Use `tools/mame/raster_transition_regression.lua` with the existing `drive.lua` and native exception observer. Set `WHPR_HW_EXCEPTIONS=1`, `WHPR_HW_ARM_FRAME=500`, `WHPR_CAMPAIGN_FIGHTER=5`, `WHPR_CAMPAIGN_WINS=2`, `WHPR_CAMPAIGN_LIMIT=16000`, `WHPR_CAMPAIGN_BANK0_SIGNATURE=002f:f130:002f:f14c`, `WHPR_LADDER_INDEX=2`, `WHPR_FIRST_OPPONENT=6`, `WHPR_FIRST_STAGE=17`, `WHPR_NEXT_OPPONENT=13`, `WHPR_FIRST_LIVE=120` and `DRIVE_SCRIPT` to the absolute path of this regression script. Launch MAME AES with the pinned software-list set and BIOS, `-debug -debugger none -nothrottle -video none -sound none -autoboot_script tools/mame/drive.lua`. `WHPR_FIRST_LIVE=999999` disables the first KO injection within the frame limit. For Fuuma use fighter 7, ladder index 6, first opponent 15 and next opponent 12. The two-fight PASS marker means the first win plus 180 stable frames of the next fight (not two wins or an ending). `tools/mame/test_campaign_matrix.py` is the unchanged full accelerated-campaign runner.

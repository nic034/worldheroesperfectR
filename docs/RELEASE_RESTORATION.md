# Release restoration

## Previous Jungle SCB2 fill restoration kit (2026-12-16)

The published `61a2ba2` release preserves the stage-local Jungle HUD
threshold and corrected native SCB2 `$BE1C/$BE1E` raster address recovery.
Its original kit remains supported by the current patcher: prior
reconstruction is byte-identical across the 24 chips, ordinary/C32 NEO,
MAME XML, BackBit and Darksoft output. Retrieve the exact earlier kit from
[the pinned commit](https://github.com/nic034/worldheroesperfectR/tree/61a2ba22a10cd038b4cd413014a193c238619c4a/patches), not an additional current IPS archive.

| File | SHA-256 |
|---|---|
| `WHPR_IPS.zip` | `0cb44ae8b46c2abae60abc8118f4782f941482be3ebb403f2d5f516c2655c182` |
| `WHPR.neo` | `a9ac852efd5534d0cec9e7899f733a6dee330601efe40805c8de75df37cd13b5` |
| `WHPR_NeoSD_C32.neo` | `6773d5206f8040e6ac1de84def5f04f42d324e6d308cf8cbc621f4c187de6206` |

[Prior qualification](PATCHER_VALIDATION.md#jungle-stage-local-scb2-fill-restoration).

## Previous Jungle HUD threshold kit (2026-12-16)

The `003d840` release corrected the stage-local HUD raster threshold.
Its original kit remains supported by the current patcher, and the next
SCB2 update retains its threshold and fixed P1 bytes. Retrieve the earlier
kit from [the pinned commit](https://github.com/nic034/worldheroesperfectR/tree/003d84078db015c024ee4385dbc261782a3e0a9c/patches), not an additional current IPS archive.

| File | SHA-256 |
|---|---|
| `WHPR_IPS.zip` | `9d4f19c7d6a42d0603a71ab9174fab2766303b4aadbb1e4aa15be9a78a03dfbf` |
| `WHPR.neo` | `244b919f52dcad32798caa5f710927333abc41ad82e5e9accf816f7cfcece57a` |
| `WHPR_NeoSD_C32.neo` | `91ae55f9239075d48a9f0aeb1e8e42dab7b0552c277c41edc2bee9dad080fa32` |

## Previous input-decoder / raster diagnostic release (2026-12-16)

The predecessor `c719c38` (same IPS kit at `093b995`) restored native
jump-direction decoding and supplied the baseline for the subsequent Jungle
raster qualification. Its original fingerprint remains accepted by the
current patcher:

| File | SHA-256 |
|---|---|
| `WHPR_IPS.zip` | `1fde00bd601986c6c59324e9999a4970747342163bd613f1165ac9d0b619b94d` |
| `WHPR.neo` | `e821a3a2e11e8c0a06add88b40c96d6ee17b6b740d5a488c24cb9c97af11fd3b` |
| `WHPR_NeoSD_C32.neo` | `2de8c29279a4ae619043ea0f8e81c76f31d43675bad648ec96602bf7b94adcae` |

The [Jungle qualification](PATCHER_VALIDATION.md#jungle-stage-local-hud-raster-threshold)
compares its unchanged program and rendering behavior with the stage-local
installer update. The original bundle is available at the pinned predecessor
commit, not as an additional IPS archive in the current release.

## Zeus Saturn and MODE SELECT audio

The character grid uses the Saturn Zeus thumbnail in four tiles at `0x18230–0x18233`. The large portrait and selection navigation retain their existing data. The cursor plays its sound once per change of option. The two-player controller input and all four confirmation buttons still use the current BIOS state.

| File or component | Algorithm | Digest |
|---|---|---|
| Repacked `WHPR_IPS.zip` | SHA-256 | `34ac0af9c7c97d7adfe60eab2d5d34f2a4dbbc578f935b5cf2145bc1866b8d9a` |
| Previous `WHPR_IPS.zip` | SHA-256 | `7b8a71963442254feb977c0b9a2e1f168ef80488463bdc2976d34036448af706` |
| `WHPR.neo` | SHA-256 | `58d334a3dd81bc7338c12a932d884976101185f967f69408e7b25340b27ffc6a` |
| `whpr-p2.p2` | CRC32 / SHA-1 | `fe528bbf` / `9c2fdaecacafd35afba279e0369eee25e2b1653b` |
| `whpr-c3.c3` | CRC32 / SHA-1 | `43806f7a` / `2050c70d728eb8d3d30566febaf3e023b00dae81` |
| `whpr-c4.c4` | CRC32 / SHA-1 | `8fb91254` / `1cdc24130966b2aa37ef93c08cdcb9f2e795eb08` |

The repacked kit includes the patcher that checks the bundled MAME XML against the final-stage XML. Both kit revisions produce the same NEO.

The extracted patcher reconstructed all 24 components from stock WHP and generated the same NEO as the tested build. MAME 0.276 accepted the resulting XML and ROM set. The earlier NeoSD playtest kit remains supported by the same patcher. [Installation and checks](PATCHER_VALIDATION.md#zeus-saturn-kit-verification).

MAME AES confirmed the thumbnail change in the character grid. The cursor sound replay passed on AES and MVS at one and two players. The floor text shift on the two Death Match rings remains under investigation. [Ring measurements](CROM_DEATHMATCH_BENCH.md#décalage-du-texte-au-sol-des-rings).

The thumbnail was sourced from rouken's Steam and Saturn comparison. The indexed image used for source builds has SHA-256 `5bed25d698b121f688cef0f39e75e4dd3650dcbd3f2c01c1f8ae9d74ae007f52`. [Portrait comparison](https://steamcommunity.com/app/3822220/images/).

## NeoSD playtest build

This build includes the animated title and the SCB1 v2 raster correction. Death Match only allows human players to recover from a knockdown. Its bonus uses the normal countdown speed even with a button held. The game stops the Death Match raster and selects WHP bank 0 before opening the original save and Game Over screens.

| File | SHA-256 |
|---|---|
| `WHPR_IPS.zip` | `e3f842bd2840b72f02d1d01ac1a3e8e2be5a2bbb9d8b488f2a25acc4d927a809` |
| `WHPR.neo` | `bf437eeb5ce898e7f6bf9f157eabb8c749b4be65f352a2bc7ba7b95a23e7ffb9` |

MAME 0.276 AES with UniBIOS 4.0 reproduced the published build's address error when opening `DATA SAVE` with an emulated memory card. The test build reached `DATA SAVE`, `GAME OVER` and `BEST HEROES` on the same route. On the route without a card, Death Match raster writes during Game Over fell from 12,672 to zero. The same bonus took 350 frames with and without A held and awarded the same score. In the first-knockdown CPU fixture, the published build recovered and the test build completed the count.

The kit's extracted patcher reconstructed all 24 ROM components from `WHP.zip`. The generated NEO and XML matched the tested build byte for byte. MAME accepted the reconstructed ROM and passed the Normal match and all eight Death Match stage loading, banking and timer checks.

On the reconstructed release, MAME AES reads matched all 1,048,576 bytes of every bank for selectors 0 through 7. The fixed P1 window matched from `0x000080` through `0x0FFFFF`, past the BIOS vector overlay. The NEO program payload matched the 2 MiB P1 followed by the 7 MiB P2 in chip order. [Program memory map](../README.md#rom-architecture).

The Metal Mesh background was compared with WH2 across a 336-line vertical scroll cycle. The reported seam and the extensive in-fight tile corruption still need verification on a NeoSD cartridge. The tests used injected knockdowns to reach the result screens.

### Character and mode selection follow-up

The 24 ROM payloads decoded from `WHPR.neo` match their MAME counterparts byte for byte, including both lanes of every C-ROM pair. MAME 0.276 AES and MVS both passed the Muscle Power selection timeout and the button-confirm paths for Zeus, NEO-DIO and Son Gokuu through to combat. These runs used joystick and button inputs.

In a diagnostic MAME copy, mirroring the lower 32 MiB of C data into the upper half simulated ignoring bit 18 of the sprite tile number. The portrait grid was pixel-identical and the settled VS screen was pixel-identical. `MODE SELECT` produced the repeated yellow mosaic seen in the NeoSD clip. This screen used 831 upper-half entries among the 843 SCB1 tile entries sampled after the transition. The simulation demonstrates the effect of this address alias. Its cause on the physical cartridge remains open.

## NeoSD C32 diagnostic candidate

`WHPR_NeoSD_C32_Test.neo` has SHA-256 `4932b1bc995a4833d50a7131192096d216e28f1e3adf9ddc97e2ea2cd46e1b73`. The header still declares a 64 MiB C region and retains the original NGH. The test moves the tile data into unused ranges below 32 MiB and updates its references. The title logo and Zeus portrait tiles at `0x18000–0x18233` retain their addresses.

| Original tile range | New tile range |
|---|---|
| `0x40000–0x47FFF` | `0x28000–0x2FFFF` |
| `0x48000–0x4FFFF` | `0x38000–0x3FFFF` |
| `0x50400–0x57FFF` | `0x18400–0x1FFFF` |

The first 1,024 tiles of the third source block are blank and resolve to an aligned transparent run at `0x28200`. The selector translates its 2,944 saved SCB1 entries and the four routines that write new tile pairs. The six arena banks translate the column streams, panoramas and the imported sprite frames at build time. Their executable code and data placements remain the same.

The 24 chip payloads extracted from this `.neo` match the MAME set, and the MAME 0.276 software audit passes. All 168 captures from eight Death Match runs match the previous unaffected rendering and the candidate with the bit-18 alias simulated. The five trap scenarios pass with the alias simulated. AES and MVS mode selection also pass with the alias simulated. A few frames in the selector entry and exit transitions differ from the previous build. The settled screens match, and the candidate transitions are identical with and without the simulated alias.

The [C-ROM bench](CROM_DEATHMATCH_BENCH.md) passed 76 MAME executions, with 346 matching C32 captures with and without the simulated alias. Metal Mesh kept a horizontal camera offset of zero with all three skies. The NeoSD cartridge test remains open for the reported background seam and tile corruption.

## SCB1 v2 raster release

This historical 9 MiB kit integrates SCB1 v2 into the P2 delta in `final.zip`. Its stock-ROM patcher generates the matching MAME software set and the same NEO checked on the MiSTer loader and RTL bench. The current 8 MiB compact kit is documented in [PATCHER_VALIDATION.md](PATCHER_VALIDATION.md#backbit-platinum-mvs); its rendered startup logo on MiSTer requires [separate qualification](STARTUP_LOGO_VALIDATION.md).

| File or component | Algorithm | Digest |
|---|---|---|
| Complete `WHPR_IPS.zip` kit | SHA-256 | `6fefb09b3bf07b1959e414e21030a805aa6582a643711ccdd56e829e75e36739` |
| `base.zip` inside the kit | SHA-256 | `073e06cef9055be58427e12468ebf06a8b6e27af064a5235316ada67148d1cf6` |
| `final.zip` inside the kit | SHA-256 | `ae884b0a02dc36885dffee5e258ec94869fb80d71c91bbdcf8dbe1e11ebd95de` |
| `WHPR_Patcher.py` | SHA-256 | `becd4ef1d96654319e0fcfa35c2aa642acfa378f55258a08423d2bd9c2e770c3` |
| Release `neogeo.xml` | SHA-256 | `e5629eb7ad16061edaf9d5167b43e3bf1b0d616fa819408e8e08f7582b9f6ce1` |
| `whpr-p1.p1` | CRC32 / SHA-1 | `3888aaa5` / `fce61442522b445615accabea47cf1bd60b3426b` |
| `whpr-p2.p2` | CRC32 / SHA-1 | `54ff9741` / `659537af6a112ab390a0c2d91504e8e94c2de7c5` |
| `WHPR.neo` | SHA-256 | `524e783a8bef748f0fb6909051fbc26241826bc01907503c0b7504228d99f4dd` |

See the [installation and hardware test scope](../patches/README.md#scb1-v2-validation) and [unified-kit verification](PATCHER_VALIDATION.md#scb1-v2-kit-verification).

## Title reveal release

The logo appears from left to right on entry. The diagonal highlight continues on a 128-frame cycle. The release changes two bytes in P1 at `0x4D82A–0x4D82B` and 372 bytes in the title routine and palettes in P2 at `0x3020C–0x303A7` in chip order. The other 22 ROM members match the previous restored release byte for byte.

The release kit and software list were published together at [`f15ae0d`](https://github.com/nic034/worldheroesperfectR/commit/f15ae0d9e2fb58088dace119e7d8d02709d07eeb).

| File or component | Algorithm | Digest |
|---|---|---|
| Complete `WHPR_IPS.zip` kit | SHA-256 | `50799c97c72125224cb7cca6db19af170bcd9d71bdf142c57ceaa65ce167c408` |
| `base.zip` inside the kit | SHA-256 | `073e06cef9055be58427e12468ebf06a8b6e27af064a5235316ada67148d1cf6` |
| `final.zip` inside the kit | SHA-256 | `6c35de9811cdf0dc20ebd7349847709fd7a1a9261e87254c21ea2720063e199e` |
| `WHPR_Patcher.py` | SHA-256 | `7559c884a86248c59ec886cac77aec65c3118f7c54a2761c4d86a488dc8f3643` |
| Release `neogeo.xml` | SHA-256 | `2086f8ec37b2402b16354fdf96b437e2618d1569a60ece668ea2692cd78f5f6e` |
| `whpr-p1.p1` | CRC32 / SHA-1 | `3888aaa5` / `fce61442522b445615accabea47cf1bd60b3426b` |
| `whpr-p2.p2` | CRC32 / SHA-1 | `f47fae4b` / `45c91bec957b357a44719382b8d6eb10af9b4853` |
| `WHPR.neo` | SHA-256 | `82745505375928419d6ed211a8f50d26b07090869999b8add2f2656e9626eca5` |

The bundled patcher reconstructed all 24 ROMs, XML and NEO from original WHP.zip. MAME 0.276 accepted the resulting software set. The title test checked two appearances each on AES and MVS with zero errors and zero sprite leaks. Both platforms reached a stable match through START and each of Normal Game and Death Match.

On AES and MVS, a warm reset from the title returned to the first reveal frame and a subsequent Normal Game completed the startup checks. On AES, all eight Death Match arenas (`0x15–0x1C`) passed the stage and bank checks, raster initialization and the first timer decrement from 200 to 199.

See the [published-file audit](PATCHER_VALIDATION.md#title-reveal-kit-verification). To repackage this release, use the verified stock-base IPS and a normalized target build.

```sh
python3 tools/build/create_stock_bundle.py previous/WHPR_IPS.zip normalized/neogeo.xml WHPR_IPS.zip \
  --stock /path/WHP.zip --target normalized/whpdm.zip
```

## Previous restored release

The original full bundle produced a P1 that omitted seven source-level fixes. The second IPS stage reverted five fixes, and the first stage lacked the other two. The P1 update restores 31 bytes. See the [seven corrections and ROM maps](../README.md#restored-corrections).

### Patch files

With the original bundle, the current patcher verifies its SHA-256 and checks the intermediate P1 identity before restoring the seven fixes. It checks an external `WHPR_IPS.ips` against its built-in copy and uses the built-in copy when the external file is absent. The previous corrected bundle already produces the restored P1. See the [installation guide](../patches/README.md).

### Checksums

| File or component | Algorithm | Digest |
|---|---|---|
| Original full `WHPR_IPS.zip` | SHA-256 | `373c9566272a2957ae13693fd3ea3290ff608e0c487354943dee01f1a72180ca` |
| Corrected `WHPR_IPS.zip` (patch stages and manifest only) | SHA-256 | `b44c701438879ab8a648771cff6dfb2478042d569aa2f3403c5e005820a8b2f9` |
| Complete `WHPR_IPS.zip` kit | SHA-256 | `1d701a2c119b54768c062cfd82245f607f512e3c92b58667f0e8df4944876fce` |
| `WHPR_IPS.ips` | SHA-256 | `34ad2c8648bcca65899a09490c66b29e340f0197cce6daf8d586040c2774f353` |
| Original-bundle P1 before the update | CRC32 / SHA-1 | `c238e2cf` / `f6fc2dd9e98cafe3759770242c53351464aa9eed` |
| Corrected P1 | CRC32 / SHA-1 | `1c179c73` / `0c60aa6a477567903a8ee5aaac3483377d5791f5` |
| P2 with the MODE SELECT fix | CRC32 / SHA-1 | `627a80ca` / `3d67d32c7e222480e18bd33f6fe61b45c95fbf7c` |
| `WHPR.neo` | SHA-256 | `b13404f33d57010e0d5f7d99f53cfa37c36cc6ca87c6451ba76bd007968162d9` |

### Validation

- The complete kit passed the Linux CLI reconstruction from original `WHP.zip` using the Python script extracted from the kit. The patcher verified all 24 output components, the output XML matched the kit's copy byte for byte, and `WHPR.neo` matched the SHA-256 above.
- Linux CLI reconstructions from stock `WHP.zip` passed with the original bundle plus `WHPR_IPS.ips`, the original bundle plus the built-in update, and the corrected bundle. All three produced identical content for all 24 ROMs, identical XML and the expected NEO digest. An invalid external IPS was rejected without publishing output on the original-bundle path.
- The earlier corrected-release qualification passed the MAME 0.276 software audit, both players' 11 selector trials and the timer comparison at 0, 30, 70, 99, 100 and 255. The timer preserves values in range and clamps higher values to 99. See the [mode-select test details](MODE_SELECT_INPUT.md).
- Full anti-loop replays, a complete source rebuild, native Windows UAC testing, final Geolith input confirmation and physical hardware qualification are open. The individual gameplay reports identify the binaries they tested.

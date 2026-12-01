# Release restoration

## SCB1 v2 raster release

The current kit integrates SCB1 v2 into the P2 delta in `final.zip`. The regular stock-ROM patcher generates the matching MAME software set and the same NEO checked on the MiSTer loader and RTL bench.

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

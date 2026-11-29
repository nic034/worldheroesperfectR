# Release restoration

The original full bundle produced a P1 that omitted seven source-level fixes. The second IPS stage reverted five fixes, and the first stage lacked the other two. The P1 update restores 31 bytes. See the [seven corrections and ROM maps](../README.md#restored-corrections).

## Patch files

The [complete IPS kit](../patches/WHPR_IPS.zip) contains the corrected IPS stages and the accompanying patcher and instructions. With the original bundle, the current patcher verifies its SHA-256 and checks the intermediate P1 identity before restoring the seven fixes. It uses [WHPR_IPS.ips](../patches/WHPR_IPS.ips) beside the bundle when present, checks it against the built-in bytes and falls back to those bytes when the file is absent. The corrected bundle already produces the target P1. See the [installation guide](../patches/README.md).

## Checksums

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

## Validation

- The complete kit passed the Linux CLI reconstruction from original `WHP.zip` using the Python script extracted from the kit. The patcher verified all 24 output components, the output XML matched the kit's copy byte for byte, and `WHPR.neo` matched the SHA-256 above.
- Linux CLI reconstructions from stock `WHP.zip` passed with the original bundle plus `WHPR_IPS.ips`, the original bundle plus the built-in update, and the corrected bundle. All three produced identical content for all 24 ROMs, identical XML and the expected NEO digest. An invalid external IPS was rejected without publishing output on the original-bundle path.
- The earlier corrected-release qualification passed the MAME 0.276 software audit, both players' 11 selector trials and the timer comparison at 0, 30, 70, 99, 100 and 255. The timer preserves values in range and clamps higher values to 99. See the [mode-select test details](MODE_SELECT_INPUT.md).
- Full anti-loop replays, a complete source rebuild, native Windows UAC testing, final Geolith input confirmation and physical hardware qualification are open. The individual gameplay reports identify the binaries they tested.

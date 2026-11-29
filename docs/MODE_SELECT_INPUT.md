# MODE SELECT input compatibility

The imported WH2 selector formerly consumed BIOS_P1CHANGE ($10FD97) and BIOS_P2CHANGE ($10FD9D). If the BIOS refreshes inputs twice, the direction or confirm edge may be lost. The user reproduced unresponsive directions in Geolith on Windows and confirmed that the direction-only current-state change fixes navigation. Confirmation still failed until the subsequent correction.

The release uses BIOS_P1CURRENT ($10FD96) and BIOS_P2CURRENT ($10FD9C) for selector navigation and confirmation; the confirmation mask is 0xF0 (A/B/C/D) rather than 0x70. Eight bytes change in whpr-p2.p2; the other 23 components are unchanged. The change is also applied in build_ms.py with instruction-signature guards. No change to gameplay controller handling.

| Test | Result |
|---|---|
| Deathmatch, A, ordinary MAME input | PASS |
| Deathmatch, A/B/C/D, BIOS edge reads masked | 4 PASS |
| Normal, A/D, BIOS edge reads masked | 2 PASS |
| Deathmatch, staggered P1/P2 A/B/C/D, BIOS edge reads masked | 4 PASS |
| Final public IPS reconstruction | 24/24 ROM members byte-identical, XML identical |
| MAME 0.276 software audit of reconstruction | PASS |

The 11 tests were performed on MVS with UniBIOS 4.0. The fixture masks the lower byte of BIOS input-state words only at the selector reads and observes the result in RAM (0x105F00/01). This simulates lost edges rather than running Geolith. The final two-player ABCD correction has not yet been confirmed in actual Geolith by the user. Physical NeoSD/MiSTer testing and exhaustive gameplay qualification remain open. Holding a direction can repeat the selection sound.

P2 CRC32 `627a80ca`, SHA-1 `3d67d32c7e222480e18bd33f6fe61b45c95fbf7c`.
Historical mode-select IPS SHA-256 `09ecc0aac3deeb5d5501e32877eaba33835818fa4f5165c993a173b2f01047c9`.

During P1 restoration, all 11 selector tests passed again with the same P2. Current bundle and IPS hashes are in the [release checksum table](RELEASE_RESTORATION.md#checksums).

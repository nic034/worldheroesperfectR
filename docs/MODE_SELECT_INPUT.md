# MODE SELECT input compatibility

The imported WH2 selector formerly consumed BIOS_P1CHANGE ($10FD97) and BIOS_P2CHANGE ($10FD9D). If the BIOS refreshes inputs twice, the direction or confirm edge may be lost. The user reproduced unresponsive directions in Geolith on Windows and confirmed that the direction-only current-state change fixes navigation. Confirmation still failed until the subsequent correction.

The selector uses BIOS_P1CURRENT ($10FD96) and BIOS_P2CURRENT ($10FD9C) for navigation and confirmation. The confirmation mask is 0xF0 (A/B/C/D). The original selector fix changed eight bytes in `whpr-p2.p2`. `build_ms.py` applies the fix with instruction-signature guards. The title-reveal release retains those eight bytes.

| Test | Result |
|---|---|
| Deathmatch, A, ordinary MAME input | PASS |
| Deathmatch, A/B/C/D, BIOS edge reads masked | 4 PASS |
| Normal, A/D, BIOS edge reads masked | 2 PASS |
| Deathmatch, staggered P1/P2 A/B/C/D, BIOS edge reads masked | 4 PASS |
| Final public IPS reconstruction | 24/24 ROM members byte-identical, XML identical |
| MAME 0.276 software audit of reconstruction | PASS |

The 11 tests were performed on MVS with UniBIOS 4.0. The fixture masks the lower byte of BIOS input-state words only at the selector reads and observes the result in RAM (0x105F00/01). This simulates lost edges rather than running Geolith. The final two-player ABCD correction has not yet been confirmed in actual Geolith by the user. Physical NeoSD/MiSTer testing and exhaustive gameplay qualification remain open.

## Cursor sound follow-up

The preceding NeoSD playtest build sent sound command `0xEE` every update while a direction was held. On the solo replay in MAME 0.276, the Z80 received 90 cursor commands for three changes. The current build reads the same BIOS inputs and sends the command only when the highlighted option changes. The same replay receives three cursor commands and one confirmation. Two-player replays receive six cursor commands and two confirmations. `tools/mame/verify_mode_sound.lua` passed on AES and MVS at one and two players and on the C32 candidate with the ROM C alias enabled.

The follow-up on the published Zeus Saturn kit checks three points in the sound path. The probe counts writes from the 68000 to the latch, commands decoded into Z80 RAM at `0xFD4B`, and loads of the SSG sequence buffer at `0xFD60`. It replays a held direction, another press on the selected option, and switches back and forth.

| MAME 0.276 replay | Cursor changes | Commands decoded | SSG effects started | Confirmation effects started |
|---|---:|---:|---:|---:|
| Previous kit, AES solo | 3 | 90 | 90 | 1 |
| Zeus Saturn kit, AES solo and MVS solo | 3 each | 3 each | 3 each | 1 each |
| Zeus Saturn kit, AES and MVS with two players | 6 each | 6 each | 6 each | 2 each |

The two-player fixture staggers the players' inputs. The result covers the two MAME configurations with UniBIOS 4.0. The kit tested is [the published Zeus Saturn release](RELEASE_RESTORATION.md#zeus-saturn-and-mode-select-audio).

P2 from the selector test build had CRC32 `627a80ca` and SHA-1 `3d67d32c7e222480e18bd33f6fe61b45c95fbf7c`.
Historical mode-select IPS SHA-256 `09ecc0aac3deeb5d5501e32877eaba33835818fa4f5165c993a173b2f01047c9`.

During P1 restoration, all 11 selector tests passed again with the same P2. The title-reveal release later changed the title routine in P2. See the [title-reveal kit and P2 hashes](RELEASE_RESTORATION.md#title-reveal-release).

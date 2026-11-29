# Muscle Power whiff Dropkick cartridge validation

KYSG recorded the published route on PlayStation 2. It starts with a jumping attack against crouching Ryofu. Starting around 4:19, the dropkicks alternate sides with grounded hits between crossovers. The recording shows the route without controller inputs. The sequence documented here is separate from the confirmed weak Lariat infinite.

## Stock cartridge search

MAME 0.276 ran the original cartridge on Europe MVS. All combat inputs used the controller ports. The fixture selected the fighters. Each sweep resumed the same naturally reached match from an emulator save state. A crossover requires a change in the sign of the fighters' X separation during the Dropkick, with zero hit or guard flags on Ryofu during the move.

| Input search | Complete trials | Trials with a whiffed crossover | Whiffed crossovers |
|---|---:|---:|---:|
| Grounded normals, three Dropkick strengths, spacing and buffer timings | 276 | 32 | 41 |
| Jumping attacks and Guillotine Drop, followed by crouching normals and Dropkick | 280 | 28 | 34 |
| Jumping attacks at two spacings with direction changes during the jump | 168 | 8 | 12 |
| Total | 724 | 68 | 87 |

At the crossover frame, Ryofu was grounded after knockdown (`0x1C`, 67 events), in knockdown flight (`0xA8` or `0xAE`, 19 events), or in a forced throw reaction (`0xF0`, 1 event). None reproduced the filmed sequence through ordinary crouching hit reaction. This is the result for the tested inputs on the cartridge. The available recording does not establish the exact input sequence or version differences.

## Preserved cartridge crossover

From mid-screen, crouching HK hits at frame 194 for 28 damage and knocks down Ryofu. The medium Dropkick (`0x011A`, state `0x105`) crosses him without contact at frames 205–230 while he is in state `0xAE`. Ryofu recovers and blocks the next successful attack attempt at frame 290. The four runs on the stock cartridge and the current WHP R build gave the same result in P1 and P2.

The whiff Dropkick infinite remains unverified on cartridge. The current WHP R Dropkick uses the prior gameplay code.

- [KYSG's recording, around 4:19](https://www.nicovideo.jp/watch/sm14055524)
- [ComboVid's description of the whiff Dropkick infinite](https://combovid.com/?paged=55)
- [SNK's official move list](https://game.snk-corp.co.jp/event/virtual-console/worldherosperfect/index_worldherosperfect_j.html)

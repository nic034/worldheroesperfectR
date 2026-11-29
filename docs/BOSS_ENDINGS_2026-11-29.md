# Boss match completion — 2026-11-29

The Deathmatch result controller could deadlock when fighters had crossed sides. B2_PIN assigned corners by player ID while B2_RES waited for those same positions. Collision prevented the fighters from passing each other. The fix assigns the outer corners by actual X ordering, with a deterministic P1-left tie, and checks the leftmost and rightmost positions in the result controller.

Build: 19,653,320 bytes, 24 ROM components. SHA-256: `7690401f4fca8e32aea32cbf350126663d1cfe38ac936c37281e2a71e555801f`. MAME audit passed. Common Deathmatch code margin: 108 bytes; secondary section: 42 bytes.

## Observed results

| Platform | Fighter | Mode | Outcome |
|---|---|---|---|
| AES | Zeus | DM | Win |
| AES | NEO-DIO | DM | Win |
| AES | Son Gokuu | DM | Win |
| MVS | Zeus | DM | Draw |
| MVS | NEO-DIO | DM | Loss |
| MVS | Son Gokuu | DM | Draw |
| AES | Zeus | NORMAL | Win (two rounds) |
| AES | Son Gokuu | NORMAL | Win (two rounds) |
| MVS | NEO-DIO | NORMAL | Loss (two rounds) |

These tests start through normal inputs, then accelerate the outcome by modifying life and timer. Earlier MVS loss/draw runs timed out because the driver did not follow the return to selection; corrected tracking passed. This is not a complete natural-play matrix. Two accelerated Deathmatch campaigns (AES Gokuu, MVS Zeus) each recorded 12 wins through NEO-DIO. No complete ending/credits validation is claimed. Victory portraits appear but some Japanese dialogue glyphs are corrupt. Continue, Game Over, trap KOs, all boss mirrors, audio/endings and character-table bounds remain open.

The 38-scenario suite and warm-reset matrix must be repeated on this exact build. The optional raster experiment remains off.

# Death Match oil-arena visual correction

## Reported defects and causes

Two NeoSD screenshots on the Death Match oil arena (`0x15`) show Japanese
glyphs flashing over the life bar during `ROUND BONUS` and a red/blue first
glyph in Zeus's Japanese victory quote. The user observed the overlap after
particular moves or events and identified the loaded file as the recent
`WHPR_NeoSD_C32.neo` export. Its local SHA-256 is
`28de4c516a4de0260e0b60914fec1f10a07856c1ed7bcc4f3b45610817b88686`.

The quote defect is reproducible with MAME 0.276 on AES with UniBIOS 4.0 set
to Japan. The quote uses FIX palette 1 and the original S-ROM glyphs
`0xC40`/`0xC50`. Death Match's `fixpal` replaces palette 1 with the WH2 life
bar colors and leaves it there through the victory quote. Restoring only the
original palette 1 at the quote removes the red/blue glyph.

The bar overlap is a separate FIX write conflict. The Death Match bar writes
its top line to FIX row 5, columns 5–34. WHP's native status writer at
`0x4648C` checks each player's `$6072` request flag and prints ten status
glyphs at `0x70E5` (player 1) or `0x72E5` (player 2) through the call at
`0x464E8`. A special status can also print two digits through `0x46532`.
Those addresses lie on the bar. Combat and bonus traces show 20 `0x0Axx`
glyph writes after the bar redraw. The status flags are set again by native
fighter and event routines, so clearing them only at the Death Match intro
would leave the intermittent defect. Frame-end screenshots can miss the
conflict because the bar is redrawn the next frame.

## Correction and capacity

The life bar uses FIX palette E, loaded with the same WH2 colors. Palette 1
remains available to the original Japanese text renderer. The four palette
immediates in each of the five compact Death Match P2 banks retain their
instruction lengths.

Only the Death Match bank whose `ID0=0x15` (oil arena `0x15` and its paired
arena `0x1C`) clears `$106072` and `$106172` after drawing the two bar rows,
before WHP can print status text on the same FIX cells. The other four bank
bar routines are byte-identical to the palette E build. The Normal path
still runs WHP's original bar and status writer. The status routines and
their other state remain intact. In the oil bank, the second row reuses the
saved first-row FIX address and adds one, including the two-column mirror
shift. Replacing the repeated address calculation saves eight bytes; a short
branch and one stack save cancel each other. The two four-byte clears consume
exactly those eight bytes. No P1 code or P2 code length is added. Assembling
all five banks keeps `.b2` at 6,138 bytes within its 6,144-byte window;
`B2_BARS=0x2F9402`, `barprint=0x2F94A2`, `barrow=0x2F9502`, and
`bartab=0x2F953E` remain fixed. The oil-bank segment matches the tested
guarded build, and the other four match the palette E build.

The oil-bank correction changes only P2 bytes. P1, S-ROM, C-ROM, audio, the
NEO header and the 84,283,392-byte NEO length are unchanged. Its modified
P2 offsets do not intersect the published NeoSD C32 relocation overlay. The
release image was derived from the previously published ROM with guarded old-byte checks
because a full source rebuild also requires the approved title image, which
is not present in this workspace. The source change is in
`src/asm/b2code.s`; `tools/build/dm/build_dm.py` documents the palette
assignment. The local generator and its input/output fingerprints are under
`work/visual_candidate/`. The IPS kit carries the corrected P2 payload; its
NeoSD C32 export is identified below.

## Emulator evidence

- 511 unit tests pass (build 236, MAME 255, art 20).
- MAME accepts the final oil-bank candidate software set
  (`-verifysoftware neogeo`), and the static C32 audit passes all 11
  region/layout checks.
- In 94 paired frames from Zeus's Japanese knock-out through the quote, 79
  frames are pixel-identical. The other 15 differ only in the two corrupted
  glyph cells (x=24..55, y=168..183). Hanzou's Japanese quote shows the same
  palette correction. The bar, portrait, arena and credits are identical.
- The palette E used by the title and MODE SELECT is restored after Continue
  expires and on return to selection, including a test that deliberately
  poisoned it during Continue.
- The final oil-bank C32 bench passes reference, simulated 32 MiB alias, C32
  and C32 with alias on both AES and MVS (8/8 runs). Each platform has 20/20
  identical C32 captures with and without the simulated alias.
- An instrumented Japanese Death Match replay on arena `0x15` logged the
  native status glyphs over the bar in combat and `ROUND BONUS`. Clearing the
  two request flags at the end of each bar draw in the emulator yielded 2,059
  bar draws and zero such glyph writes from frames 4,500–7,000, including the
  bonus. The unmodified replay produced thousands of overlapping glyph
  writes in the same interval.
- A direct replay of the guarded oil bank through the bonus (frames
  5,576–6,755) produced zero native `0x0Axx` writes to the bar's FIX row;
  the prior build produced 12,340 such writes across 714 frames. In the
  guarded oil-bank replay, 1,179 combat/bonus frames had all 30 upper
  `0xE4xx` and 30 lower `0xEAxx` bar tiles valid.
- A separate Japanese arena `0x15` replay selected Shura as player 1. The
  palette E build made 6,180 status glyph writes over the bar; the guarded
  oil bank made none. Both runs made 137,640 bar tile writes and followed the
  same combat phase through frame 7,000. A RAM read tap found the native
  `tst.b` at `0x4648C` was the only functional reader of either `$6072` flag
  during this replay (2,293 checks per player); the other observed bus reads
  were the read cycles of `st.b`/`clr.b` writers.
- The targeted `OUT_VisualOilGuard` arena matrix passes for `0x15`, `0x17`,
  `0x18` and `0x1C` on AES (4/4) and MVS (4/4). AES `decor_17` reaches at
  most 6 pixels and `decor_18` at most 5 pixels, exactly as with the palette
  E build.
- The final 38-scenario mode matrix passes 38/38 on AES and 38/38 on MVS.
  The direct Japanese replay of the final ZIP made zero status glyph writes
  over the bar and kept both 30-tile rows valid across 1,854 frames. Its
  Zeus quote image matches the palette E correction byte for byte.

## Discarded five-bank trial

The first guard trial changed all five Death Match banks. It passed 38/38 MVS
arena checks, and 20 arena plus 24 Continue screenshots in another replay
were pixel-identical to the palette E build. The C-ROM bench passed 2/2 runs
for each build with a memory card. However, AES arena checks passed only
36/38: `decor_17` reached 10 pixels and `decor_18` reached 9 pixels against
an 8-pixel threshold, on one frame each. Replays reproduced these results;
the palette E build reached maxima of 6 and 5 pixels respectively. That
five-bank trial is not the candidate for release. The guard is now limited
to the oil bank; the other banks retain their palette E bar code exactly.
The discarded five-bank C32 image had SHA-256
`2080eea4bb930f2876aeed606e0d1cfa5941a5d1609ead9f2e479deae2aa76a6`.

The final tested image is packaged locally as `OUT_VisualOilGuard` with NeoSD C32 SHA-256
`1ebfeae263fc701d60d066401c08078c543e984db7952ea416069156e457d20d`.
The standard NEO SHA-256 is
`a05f1aa941e146b1c061d57e200b140a1487eb77bbaf10afb83c95389b665cbd`.
The release kit `patches/WHPR_IPS.zip` has SHA-256
`eb5dd53fc84201552c0992271deac44900a9605d0d2898e1b65cacbba521d8be`.
The patcher reconstructed all 24 MAME ROM members from both supported WHP
source variants. Both produced the standard and C32 NEO fingerprints above,
matching BackBit and Darksoft exports, and both passed MAME's software-list
audit. The generated `whpdm.zip` archive byte streams differ in their ZIP
timestamps; their decompressed ROM members are identical.

## Continue and hardware-contract limits

The isolated Continue bench passed 52/52 synthetic sensor controls. All four
game routes (AES and MVS, solo and versus) logged `WHPR_RESULT ... PASS` and
reproduced the previous candidate's 20 captured screens (five per route) and
event sequences, with no CPU exception, reset or bank-window mismatch. The
overall strict hardware-contract verdict is still
**FAIL** for all four routes: the existing bank writer at PC `0x1C0E4` makes
byte writes to the mirror register `0x2FFFFE`, reported as `BANK_BYTE` and
`BANK_PORT_ALIAS`. These are present in both the previous candidate and this
oil-bank image. The versus routes also report `continue_frames: 0 < 1` and
`continue_returns: 0`; they reach the next mode selection without exercising
the solo Continue screen. Neither the clean visual comparison nor the sensor
controls override that strict result. The raw local report is
`work/visual_candidate/oilguard-continue-bench-isolated/report.json`.

Physical NeoSD confirmation by the user remains open. Emulator results do not
establish MiSTer or NeoSD behavior.

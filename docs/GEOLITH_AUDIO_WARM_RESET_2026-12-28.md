# Geolith audio reset and memory-card report (December 28, 2026)

**Historical diagnostic report.** The original investigation below did not
include an updated IPS kit or standard-layout build. The subsequent release
with both layouts and the updated kit is documented in
[Geolith navigation and card release](GEOLITH_NAVIGATION_CARD_RELEASE_2026-12-28.md).
Physical hardware qualification is still pending.

## Reproduction and fault

Geolith libretro 0.5.1, commit `b165a0dfbfcb3b048f6da3f61cbeab2cc57f9a43`,
was compiled locally. The supplied December 20 C32 NEO image was used for
the WHPR control (SHA-256
`46f9fbfbefee80ae6ca11b635b5a8a8b6d82d32d16f7f10a80f28764d260458e`).
Its P1/M1 fingerprints match the standard release manifest; its P2 and
C3-C8 do not. This does not establish standard-layout equivalence.
The user's supplied stock WHP and BIOS files were used separately for
the stock control. No audio was recorded or exported.

Run a one-player normal game, accelerate two losses by changing player
life to the KO sentinel, decline continue, return to title, start another
game, and measure aggregate PCM nonzero counts in the second fight. This
is a transition diagnostic, not natural-play or a listening test.

* Six cold AES/MVS boots (JP, US, EU, card on) have audible-signal PCM
  during the first fight. The reported cold silence was not reproduced.
* Stock MVS EU, card on: second fight has audio.
* WHPR MVS EU, card on: DATA SAVE is reached, second fight is completely
  silent. The 68000 continues issuing sound commands, but NMI reception
  stays disabled and the replay channel mute mask is zero.
* Disabling the WHPR MVS card prompt alone does **not** solve the silence.
* On the BIOS-to-cartridge handoff, the Z80 handles system command 03h.
  At the first diverging timer-A interrupt the extension RAM entry
  FC09h is zero. The same reset path also reaches the FF hook at FC0Fh
  before the regular extension installation at 0128h. Execution runs
  through cleared RAM and fails to re-enable NMI.

The original fixed-bank command-03 bank setup is retained. The candidate
adds a five-byte wrapper in the unused reset-vector padding at 003Bh and
redirects the existing call at 0DBAh. It calls native bank setup and
tail-jumps into the existing RAM-extension copier at 001Ch, then returns
to the native reset handler with the original bank mapping restored.
The ordinary initialization remains intact. No sound sample, music data
or global mute value is modified. The exact source patch was checked
against the locally tested M1 byte-for-byte.

The game's shared memory-card eligibility helper at 15196h now includes
the MVS hardware bit. This prevents the game card UI and related
game-level card access in arcade mode, without changing emulator card
presence or MVS backup RAM. BIOS-initiated card operations remain
possible; this is not a categorical ban on every BIOS card request.

## Candidate local tests

All runs below reached and produced nonzero PCM in the second fight;
NMI reception was active at the end. MVS card-enabled runs had no game
DATA SAVE prompt. AES retained its prompt; the yes-selection run recorded
one BIOS card write. Normal mode; 7,500 frames each.

| System | Region | Card | DATA SAVE | Save command | Second fight | NMI |
|---|---|---|---|---|---:|---|
| MVS | EU | On | No | 0 | 5155 | enabled |
| MVS | USA | On | No | 0 | 5155 | enabled |
| MVS | JP | On | No | 0 | 5305 | enabled |
| MVS | EU | Off | No | 0 | 5155 | enabled |
| AES | EU | On | Yes | 0 (declined) | 5905 | enabled |
| AES | USA option | On | Yes | 0 (declined) | 5905 | enabled |
| AES | EU | On | Yes | 1 (accepted) | 5505 | enabled |

Geolith maps both western AES region options to the European AES BIOS
in the tested configuration. Do not equate this with testing distinct
USA and EU AES BIOS binaries.

The initial diagnostic images also contained a proposed two-byte roster
navigation change that was not exercised in these audio tests. It is
not included in the source changes or final candidate. The navigation
issue is open; no successful live selector proof was obtained. The final
source-equivalent candidate (without the selector bytes) was rerun for
MVS EU card on and AES EU card on with accepted save. It returned the
same frame 5155 / 5505 second-fight markers and active NMI, with no MVS
prompt and one AES card write.

Limitations: normal-mode accelerated losses only, no Death Match/Turbo
audio matrix, no physical hardware or other emulator qualification,
no listening check, no fresh standard-layout full build. Do not mark the
reported cold silence or all audio regressions resolved without testing
the reporter's exact Geolith version and BIOS/build.

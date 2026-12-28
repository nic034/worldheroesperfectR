# Geolith cold-start audio and mute diagnostic — December 28, 2026

**Test-only follow-up. No P1/M1/V-ROM, other game data, patcher or IPS kit
changes.** The [December 28 field fixes](GEOLITH_NAVIGATION_CARD_RELEASE_2026-12-28.md)
remain the current release.

## Purpose

Distinguish a core which is not producing sound from a mute after its audio
callback. The reported initial USA/EU silence could be a frontend mute, a
specific BIOS/core configuration or a separate game defect. This gate
tests the first two layers independently; it does not assert that the
reporter accidentally muted their system.

The standard released `WHPR.neo` was verified by SHA-256
`b7e97e1ff7183747e6770a31ffb29346f76850b87c5600f825cce6451f6716c3`.
The core was Geolith 0.5.1, commit
`b165a0dfbfcb3b048f6da3f61cbeab2cc57f9a43`. Both the pristine upstream
core and the separate diagnostics-only build were tested. The reporter's
exact core binary, frontend and firmware dumps are still unknown.

## Acceptance gate

Each independently launched process runs a cold boot and a libretro soft
reset (`retro_reset()`), waits through the initial idle/attract phase and
enters an actual fight through controller inputs. No work RAM, sound RAM,
game settings or life are modified by the harness. It verifies the
hardware flag, BIOS-selected country, actual mode and speed at combat
entry. The Death Match menu is selected using the diagnostic PC observer;
it is not a forced game-state jump.

During each test fight, the harness measures three consecutive 120-frame
stereo PCM windows (approximately six seconds in total). The per-channel
raw threshold is at least 1% nonzero samples, peak at least 32 and RMS at
least eight PCM counts. It requires the expected PCM sample budget and, in
the diagnostic build, the Z80 NMI and new 68K sound commands in each
combat window. The idle and menu/entry window measurements are diagnostic,
not pass/fail thresholds: a game's attract screen can intentionally be
quiet.

The middle combat window is deliberately muted **in the harness's
simulated downstream sink**, without touching the actual audio callback.
The gate must detect raw audio with zero sink output (`SINK_MUTED`),
then detect recovery when the simulated mute is released. It rejects a
quiet or unilateral raw signal, missing callbacks, wrong BIOS/language,
missing combat/reset phases, wrong mode/speed, or a failed process.
This is not a real RetroArch mixer, driver or speaker measurement. No
audio is recorded, played, exported or reconstructed.

## Results

| Configuration family | Configurations | Cold/reset combat entries |
|---|---:|---:|
| AES/MVS, USA/EU/JP, card inserted/removed | 12/12 | 24/24 |
| Western AES/MVS, write-protected card | 4/4 | 8/8 |
| Western AES/MVS, existing saved card and MVS backup RAM | 4/4 | 8/8 |
| Western AES/MVS, pristine uninstrumented upstream core | 4/4 | 8/8 |
| Western AES/MVS, Normal Game at Turbo speed | 4/4 | 8/8 |
| Western AES/MVS, Death Match at Standard/Turbo speed | 8/8 | 16/16 |
| **Total** | **36/36** | **72/72** |

All 216 combat windows carried raw stereo PCM above threshold; the 72
intentional mute windows had zero downstream samples and all 144 other
windows retained signal. All 144 idle/entry windows also contained stereo
signal. In all 192 instrumented combat windows, NMI was enabled for every
sampled emulation frame and at least 11 sound commands were observed per
window. The replay's channel-ownership mask (`RP_MUTE`, FD49h) remained
zero at the sampled combat boundaries; it is not a global frontend mute.

The two additional western MVS controls used the pinned December 20
standard predecessor. Both passed cold and libretro soft-reset audio too.
This illustrates that the proven Game Over/BIOS handoff defect was not
the same as the unconfirmed cold-start report; the earlier two-loss
regression is covered by the separate [card/audio transition bench](GEOLITH_NAVIGATION_CARD_RELEASE_2026-12-28.md).

The selected BIOS archive members were observed in the core log and
fingerprinted. USA MVS uses `sp-u2.sp1`, Europe MVS `sp-s2.sp1`, and
Japan MVS `japan-j3.bin`. Japan AES uses `neo-po.bin` and both western
AES region options use **the same `neo-epo.bin`** in this core.
Thus the western AES profiles do not establish two independent AES BIOS
binaries. Persisted runs loaded previously generated local card files
(AES accepted a save in the preceding field trial) and MVS backup RAM;
the matrix verified the load log. Files are isolated per test.

[Machine-readable aggregate results](evidence/geolith-cold-audio-2026-12-28.json).

## Reporter follow-up (RetroArch if applicable)

Use the standard `WHPR.neo`, remove any content-specific override from the
test only after making a backup, and restart the core after changing the
system/region [as documented by Libretro](https://docs.libretro.com/library/geolith/).
Do not delete the user's actual saves. A fresh test save directory is
sufficient. Check RetroArch Settings > Audio for audio enabled, mute off,
normal volume and the intended output device. Check the mute hotkey and
active core/content overrides. A read-only helper reports explicitly
configured audio/mute/volume/driver values and warns about hotkeys; it
does not determine runtime state.

- Exact Geolith version and platform/frontend, including whether the
  reporter uses libretro/RetroArch or another frontend.
- Exact WHPR NEO SHA-256, AES/MVS mode, region, observed BIOS filename or
  CRC/SHA and card enabled/protected state; whether the intro, menu and
  first fight are each silent.
- Test the same content with mute explicitly disabled and with a fresh
  save directory, then reproduce using a **copy** of the original saves.
- Whether stock WHP exhibits the same issue on that setup.

Upstream references:
[RetroArch audio configuration](https://github.com/libretro/RetroArch/blob/master/retroarch.cfg),
[configuration override precedence](https://docs.libretro.com/guides/overrides/).

## Reproduction and limits

See [build and run instructions](../tools/geolith/README.md#cold-start-and-mute-gate).
The C classifier passed six synthetic controls on each host build;
the Python validator and field-check helper passed ten ROM-free unit
tests. These are first-fight audio checks, not complete natural-play
campaigns or full Death Match arena transition validation. Actual
RetroArch/OS audio output, the exact reporter's setup, physical Neo Geo,
MiSTer and existing MAME raster/floor regressions remain unqualified by
this gate. The IPS archive SHA-256 is unchanged:
`43fe0eea303828cac7fdd6e49dfd555fcb4ba9c5b3b90f627d30787691f57120`.

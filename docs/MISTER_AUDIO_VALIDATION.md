# Death Match audio on MiSTer FPGA

**Status: not reproduced on MiSTer.** Use the standard `WHPR.neo`, not the NeoSD C32 export. The checks below concern the Neo Geo FPGA core, not Geolith, a NeoSD cartridge or emulator audio.

## Pin the two playtest builds

Rebuild from the same supported stock input with the corresponding IPS kit. Hash the extracted `.neo` actually loaded on the MiSTer:

| Build | Standard `WHPR.neo` SHA-256 |
| --- | --- |
| [Continue fix, before the cadence change](https://github.com/nic034/worldheroesperfectR/tree/208460553241c1881d223681074eee8d9d38e218/patches) | `93e1d772a8ddf03d25a1cca3b925f0199113c44f7a7859823ae5644fed1ae060` |
| [Continue and cadence fixes](https://github.com/nic034/worldheroesperfectR/tree/2ed97624f509c78b6d686c0a971a98e058f589ff/patches) | `b23cb48899a6366735cb3e9d5e71d8633eb46c5e0f912d675bee91ef95a7d039` |

Binary comparison: these builds contain the same 256 KiB Z80 program and 8 MiB ADPCM data, with no second ADPCM region. The 68000 program differs. Equal audio data does not rule out changes in when the 68000 sends sound commands, nor does it test the core's playback.

## Capture a matched pair

1. Note the Neo Geo core build, AES/MVS setting, BIOS, PAL/NTSC mode and audio output. Keep them fixed between captures. Reset/reload the core between builds.
2. In **Satellite Beam**, record music for a few seconds with no attacks, then stay near the hazard long enough to capture two laser bursts. If a different arena was reported, repeat its exact trigger as well. Capture the picture and sound together so the event can be aligned with the audio.
3. Record one **NORMAL** control with the same fighters and output. If only one audio output, BIOS or core mode is affected, verify that with a separate run, changing only one setting.
4. Save the arena, trigger and timecode. Mark whether the music drops, the effect is missing or repeated, or the whole output crackles. Report what is audible; a regular delay is not equivalent to a missing channel.

If only the later build reproduces the issue with the same settings, inspect game timing before changing the audio data. If both builds do, do not attribute it to the cadence patch. If the NORMAL control also drops audio, first compare another output or capture path. Do not mark the issue fixed until the affected path has been rechecked on MiSTer.

Report through the [hardware compatibility form](https://github.com/nic034/worldheroesperfectR/issues/new?template=hardware-compatibility.yml). Attach a short clip and its metadata, not ROM or BIOS files.

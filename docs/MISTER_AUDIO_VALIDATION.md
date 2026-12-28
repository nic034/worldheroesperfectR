# Death Match audio on MiSTer FPGA

**Status: not reproduced on MiSTer.** Use the standard `WHPR.neo`, not the NeoSD C32 export. The checks below concern the Neo Geo FPGA core, not Geolith, a NeoSD cartridge or emulator audio.

## Identify the release and comparison build

Rebuild from the same supported stock input with the corresponding IPS kit. Hash the extracted `.neo` actually loaded on the MiSTer:

| Build | Standard `WHPR.neo` SHA-256 |
| --- | --- |
| [Continue fix, before the cadence change](https://github.com/nic034/worldheroesperfectR/tree/208460553241c1881d223681074eee8d9d38e218/patches) | `93e1d772a8ddf03d25a1cca3b925f0199113c44f7a7859823ae5644fed1ae060` |
| [Continue and cadence fixes](https://github.com/nic034/worldheroesperfectR/tree/2ed97624f509c78b6d686c0a971a98e058f589ff/patches) | `b23cb48899a6366735cb3e9d5e71d8633eb46c5e0f912d675bee91ef95a7d039` |
| [Previous kit with centered Zeus](https://github.com/nic034/worldheroesperfectR/tree/328c356/patches) | `dd4f73278e66c332467877132d50bc8226adc77263cd987ae604dcfaefd9a950` |
| [Death Match clock and audio update](https://github.com/nic034/worldheroesperfectR/tree/0cc8936/patches) | `d47bfa1a0b5ce233442142ca95cbb9688404157b699982d2667476faee6a7472` |
| [Jungle cadence update](https://github.com/nic034/worldheroesperfectR/tree/81c384f/patches) | `c3b6e16a26528bb17c29477dab3130519f0f4a317dc9e571dff74f3bc7b1a5f2` |
| [Standard and Turbo update](https://github.com/nic034/worldheroesperfectR/tree/18445a8/patches) | `ec84f7d68c96798707c12f3c0065de83671a4956b21ab4275de4271da4fe0fa3` |
| [Jungle interrupt update](https://github.com/nic034/worldheroesperfectR/tree/66d258b/patches) | `7b7eaf01780fc0b37670a0e67239e766c84d967aa8db92e9aee23de776fcade8` |
| Earlier audio-tested kit | `78a73bb5a0a8be6d35f673ccc08f5db8505c4fdc7e8813fe758a7081e80b3b53` |
| Historical December 20 kit (tested in this report) | `de9036a08e08afab7b99675f50b4e779eb4414639a58315f0830e7d9e2832b3a` |

The first two builds contain the same 256 KiB Z80 program and 8 MiB ADPCM data, with no second ADPCM region. The 68000 program differs. Equal audio data does not rule out changes in when the 68000 sends sound commands, nor does it test the core's playback.

## Satellite Beam reference trace in MAME

Run `tools/mame/test_combat_performance.py --satellite-audio --profile aes:unibios40 --profile neogeo:euro` with the rebuilt kit, BIOS and output paths. The trace logs the 68000 command, the Z80 latch read and reply, and YM2610 key-ons. It uses a 1,200-frame controller replay on Satellite Beam (`0x1A`) and retains the raw `satellite-audio.csv` in each run directory.

Use `--satellite-wav` to record the same replay as `satellite-audio.wav`. The JSON report lists the exact key-on times relative to emulator reset. In a physical MiSTer recording, align the captures by the first visible beam burst and compare the subsequent bursts against those markers. The MAME bench checks that the capture contains audio at the last `AA` event. That check measures mixed output and cannot attribute sound energy to an individual YM2610 channel.

The four WAV runs on MAME 0.276 produced 48 kHz recordings. A and B agreed within each BIOS profile. The Z80 acknowledged all 210 commands on AES and all 206 on MVS, including the music start sequence `FC 04 50`. The longest reply took 71.7 µs on AES and 71.4 µs on MVS. Use the key-on markers from the corresponding BIOS profile when comparing audio. YM2610 channels below are numbered from 1.

| Effect command | AES dispatches / ADPCM-A key-ons | MVS dispatches / ADPCM-A key-ons | Channel | Sample bytes in the V region |
| --- | ---: | ---: | ---: | --- |
| `AA` | 12 / 12 | 10 / 10 | 4 | `0x383D00–0x3855FF` |
| `A3` | 10 / 5 | 10 / 5 | 6 | `0x67BA00–0x67C3FF` |

The first five `A3` dispatches arrived while a preceding sound was still within its playback window on channel 6. In an isolated MVS replay, replacing only the preceding `65` command with zero at frame 2,509 restored all five key-ons at frames 2,526–2,534. This reproduced the voice conflict in MAME.

An isolated A/B test changed only the `A3` entry's voice selector. With channel 5, the first five `A3` dispatches produced key-ons and the final five did not, on both BIOS profiles. The combined `0x30` selector did not produce the required `A3` key-ons. These candidates were rejected. A valid routing change needs to preserve both bursts and other effects, then pass the same replay and the physical MiSTer capture.

### Satellite Beam audio routing in the current kit

The current kit retains the `A3` routing to voice 5 when voice 6 is occupied and voice 5 is available, allowing later commands in the same burst to reuse the selected voice. Voice 6 stays the normal route. The native priority check still applies. In the audio-tested kit, MAME 0.276 recorded starts for all ten `A3` commands with each BIOS. The preceding sampled sound started on the same seven frames as the previous kit for each profile. All `AA` commands still produced key-ons. The AES replay dispatched ten `AA` commands with the audio-tested kit and twelve with its predecessor. The WH2 table entries and ADPCM sample bytes match the baseline export.

Compare the two releases' `WHPR.neo` files on the same MiSTer core and audio output. In MAME, add `--satellite-all-beam-starts` to the capture command to fail a run when `A3` dispatches are missing distinct key-ons. Physical audio and variation across other fights remain open.

The Jungle and Standard/Turbo updates passed the 1,200-frame replay with WAV capture on both profiles. The audio-tested kit again recorded ten key-ons for `AA` and ten for `A3` on each profile. The earlier OilGuard visual correction changed P2 only. The 20 December combined ending release changes P1 and P2; M1 and all V-ROM sample bytes still match the audio-tested export from both supported stock inputs.

The final standard export (`WHPR.neo` SHA-256 `de9036a08e08afab7b99675f50b4e779eb4414639a58315f0830e7d9e2832b3a`; P1 SHA-1 `c883ff8a8e0a0e1b09b658ebcc1339e668376731`; P2 SHA-1 `d242ef038acb29d8e8612ccccdeb686529bf95e2`) passed the Satellite Beam replay on MAME 0.276 with AES UniBIOS 4.0 and MVS Europe BIOS, rebuilt from both stock inputs. All four requested 1,200-frame runs passed at their first MAME boot attempt, each with a 48 kHz WAV. In each profile the A and B audio CSV and WAV were byte-identical. Each run matched all 206 68000 sound sends to Z80 latch reads and replies, including the music start `FC 04 50`; the longest reply was 71.4 µs on AES and 71.8 µs on MVS. Both profiles had 10/10 `AA` ADPCM-A key-ons on channel 4 and 10/10 distinct `A3` key-ons, first five on channel 5 and last five on channel 6. The mixed WAV contained audio at the final `AA` marker. The raw traces, WAVs and report are in `work/jack_camera_release_candidate/satellite_audio_A/` and `satellite_audio_B/`; those work files are local validation evidence rather than files distributed with the IPS kit.

A separate representative Hanzou ending replay on the same P1/P2 passed on AES and MVS: no observed CPU exception, 50 sound sends and 50 latch reads per profile, 737 and 736 FM key-ons respectively, and nonzero audio in the sampled ending window of each 48 kHz stereo WAV. This establishes mixed output for that route, not every character ending or individual sound channel. The MiSTer core and physical audio output still require the matched capture below.

The `AA` and `A3` primary command entries match the supplied stock WH2 dump, and the 6,400-byte and 2,560-byte ADPCM samples match it byte for byte in the standard `WHPR.neo` rebuilt from either stock input. Both addresses fit in the 8 MiB V region. These checks cover command delivery, voice allocation in the emulator and the exported samples. The MiSTer core and its physical audio output still require the matched capture.

Run `python3 tools/build/verify_exports.py OUT --satellite-reference /path/to/wh2.zip` to validate the standard export and detect changes to those two command entries, out-of-bounds sample pointers or mismatched ADPCM bytes. This check passed on the A and B builds from the supplied WH2 archive.

## Capture a matched pair

1. Note the Neo Geo core build, AES/MVS setting, BIOS, PAL/NTSC mode and audio output. Keep them fixed between captures. Reset/reload the core between builds.
2. In **Satellite Beam**, record music for a few seconds with no attacks, then stay near the hazard long enough to capture two laser bursts. If a different arena was reported, repeat its exact trigger as well. Capture the picture and sound together so the event can be aligned with the audio.
3. Record one **NORMAL** control with the same fighters and output. If only one audio output, BIOS or core mode is affected, verify that with a separate run, changing only one setting. If the core build exposes individual ADPCM-A toggles, use a second capture with channel 4 or 6 muted to identify the affected sound. Keep all channels enabled in the baseline. [Neo Geo core source](https://github.com/MiSTer-devel/NeoGeo_MiSTer/blob/master/neogeo.sv)
4. Save the arena, trigger and timecode. Mark whether the music drops, the effect is missing or repeated, or the whole output crackles. Report what is audible; a regular delay is not equivalent to a missing channel.

If only the later build reproduces the issue with the same settings, inspect game timing before changing the audio data. If both builds do, do not attribute it to the cadence patch. If the NORMAL control also drops audio, first compare another output or capture path. Do not mark the issue fixed until the affected path has been rechecked on MiSTer.

Report through the [hardware compatibility form](https://github.com/nic034/worldheroesperfectR/issues/new?template=hardware-compatibility.yml). Attach a short clip and its metadata, not ROM or BIOS files.

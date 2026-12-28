# Geolith targeted field diagnostics

For the December 28 release, use the standard NEO from the published
patcher and your own Neo Geo BIOS files. No ROMs or captured audio are
included in this test utility. It was run on Linux, Geolith 0.5.1 commit
`b165a0dfbfcb3b048f6da3f61cbeab2cc57f9a43`.

The diagnostics-only patch adds native 68K cursor/card counters, Z80 NMI
and replay-state observations, and a short trace around the BIOS handoff.
It is for the pinned upstream source, *not* a game fix or a production
emulator release. The selector bench uses only actual controller inputs.
The card/audio scenario accelerates two losses via the KO sentinel;
it counts PCM samples but does not record, play or export music.

From the WHPR checkout, with a separate pristine Geolith source checkout:

```sh
GEOLITH=/path/to/geolith
git -C "$GEOLITH" checkout b165a0dfbfcb3b048f6da3f61cbeab2cc57f9a43
git -C "$GEOLITH" apply "$PWD/tools/geolith/geolith-0.5.1-observers.patch"
make -C "$GEOLITH/libretro" -j4 platform=unix
for bench in selector_bench card_audio_bench; do
  cc -O2 -I"$GEOLITH/deps/libretro-common/include" "tools/geolith/$bench.c" \
    -L"$GEOLITH/libretro" -Wl,-rpath,"$GEOLITH/libretro" \
    -l:geolith_libretro.so -o "/tmp/$bench"
done
```

Supply your patched `WHPR.neo`, the directory containing the appropriate
user-owned `aes.zip` and `neogeo.zip`, and a fresh writable save directory.

```sh
mkdir -p /tmp/whpr-selector-p1 /tmp/whpr-card-mvs /tmp/whpr-card-aes
/tmp/selector_bench /path/WHPR.neo /path/bios /tmp/whpr-selector-p1 aes eu on 1 target
LOSS=1 /tmp/card_audio_bench /path/WHPR.neo /path/bios /tmp/whpr-card-mvs mvs eu on 7500
LOSS=1 YES=1 /tmp/card_audio_bench /path/WHPR.neo /path/bios /tmp/whpr-card-aes aes eu on 7500
```

For the 76-edge selector audit, run `up`, `down`, `left`, and `right`
instead of `target` in separate fresh runs. Repeat for `aes` / `mvs` and
controller `1` / `2`. For the local C32 comparison, substitute the
NeoSD C32 export (not recommended for actual Geolith play).
Use a different save folder for each run. Each direction group must print
19 observed edges and PASS. Target mode must reach an active fight as Zeus.
Audio mode must reach the second combat with NMI enabled (`z80=010000` for
normal mode), nonzero subsequent PCM windows, no MVS game prompt, and one
card write on the AES YES run. Inspect the counters; the audio harness
itself is an observer, not an assertive acceptance gate.

[Release evidence and limitations](../../docs/GEOLITH_NAVIGATION_CARD_RELEASE_2026-12-28.md).

## Cold-start and mute gate

The assertive `cold_audio_bench.c` uses input-only first-fight scenarios.
The Python matrix checks the selected BIOS, actual country/mode/speed,
raw stereo signal, simulated downstream mute and subsequent recovery.
The diagnostic core provides NMI/command observations and Death Match
mode-screen PC detection. The same C host also supports a pristine
upstream core for independent Normal-mode checks.

With the instrumented checkout above, compile:

```sh
cc -O2 -Wall -Wextra -I"$GEOLITH/deps/libretro-common/include" \
  tools/geolith/cold_audio_bench.c -L"$GEOLITH/libretro" \
  -Wl,-rpath,"$GEOLITH/libretro" -l:geolith_libretro.so -ldl \
  -o /tmp/cold_audio_bench
/tmp/cold_audio_bench --selftest
```

For a pristine core, use a **separate** clean checkout of the same upstream
commit, build it with the same make command (do not apply the observer
patch), and repeat compilation with its directory in place of
`$GEOLITH` and output `/tmp/cold_audio_pristine`. The two executables
must link their respective core libraries (the evidence checks observer
presence).

```sh
python3 tools/geolith/cold_audio_matrix.py \
  --bench /tmp/cold_audio_bench --plain-bench /tmp/cold_audio_pristine \
  --rom /path/OUT/WHPR.neo --bios /path/bios \
  --out /tmp/whpr-cold-gate-new --deathmatch --jobs 4
```

Add `--aes-card /path/previous-aes.mcr --mvs-card /path/previous-mvs.mcr
--mvs-nv /path/previous-mvs.nv` for the four persisted profiles.
Generate local card files with the earlier `card_audio_bench` (AES YES=1)
or use copies of existing test saves. The runner validates sizes and
copies into new isolated directories; it never edits supplied saves.
Optionally pass `--baseline /path/previous-standard.neo` for two
independent diagnostic controls. Without optional pristine/seed inputs,
the matrix is smaller than the published 36-profile run.

Only `evidence.json` contains portable aggregate results; other
output-directory contents can include local save files and core logs.
Do not commit ROMs, BIOS archives, saves or raw audio. The gate returns
nonzero if any release scenario fails. Prior-version controls are logged
separately. Run the ROM-free tests with:

```sh
cd tools/geolith
python3 -m unittest -v test_cold_audio_tools.py
```

For a RetroArch field report, the following read-only helper inspects
explicit settings in the order provided by the tester. Supply only the
actual loaded layers; it warns about unresolved includes and does not
inspect runtime mute state or OS output.

```sh
python3 tools/geolith/retroarch_audio_preflight.py \
  /path/retroarch.cfg /path/Geolith.cfg /path/WHPR.cfg
```

[Cold-start evidence, limitations and reporter checklist](../../docs/GEOLITH_COLD_AUDIO_GATE_2026-12-28.md).

## Death Match visual and palette gate

Apply both observer patches to the pinned Geolith checkout (the second patch
adds read-only line-buffer, active palette-bank and palette-writer observations):

```sh
git -C "$GEOLITH" apply "$PWD/tools/geolith/geolith-0.5.1-visual-observer.patch"
make -C "$GEOLITH/libretro" -j4 platform=unix
cc -O2 -I"$GEOLITH/deps/libretro-common/include" \
  tools/geolith/deathmatch_visual_probe.c -L"$GEOLITH/libretro" \
  -Wl,-rpath,"$GEOLITH/libretro" -l:geolith_libretro.so -ldl \
  -o /tmp/deathmatch_visual_probe
mkdir -p /tmp/whpr-factory-aes
/tmp/deathmatch_visual_probe /path/OUT/WHPR.neo /path/bios \
  /tmp/whpr-factory-aes aes eu normal 16 > /tmp/whpr-factory-aes/run.log
python3 tools/geolith/verify_deathmatch_palette.py --rom /path/OUT/whpdm.zip \
  --run /tmp/whpr-factory-aes --stage 16
```

Repeat with stages `15` through `1c`, `aes` and `mvs`, and `normal` and
`turbo` (speed). Each run requires a fresh writable save directory. The
observer explicitly sets the resistor-network palette so a headless
frontend cannot silently measure a black framebuffer. The probe uses the
existing stage-selection debug latch and regular fight inputs; it makes no
other gameplay RAM writes. `TOP_CROP=0` enables the uncropped-top test;
`NORMAL_MODE=1` chooses normal rather than Death Match. `CAPTURE_LOCAL=1`
optionally stores local frame captures for the ROM owner (never commit these).
The verifier compares to the actual loaded NEO or MAME program image and
returns failure if palette integrity is violated. Use the actual C32 NEO
as `--rom` for a C32 diagnostic; the standard program is not an exact
reference for C32 palette-table gap bytes. The detector is not a global
raster or visual release gate. Keep raw CSVs and images local; use aggregate
counts for publication.

[Results and limitations](../../docs/GEOLITH_DM_PALETTE_2026-12-28.md).

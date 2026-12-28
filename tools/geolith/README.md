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

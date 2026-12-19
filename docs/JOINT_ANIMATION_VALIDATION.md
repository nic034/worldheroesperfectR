# Original extension animation package qualification

This developer-only update joins the original hybrid animation VM with
the existing structural preflight. It uses only arbitrary original
diagnostic data, not a game character's assets or native scripts. It
does not activate a new character or modify any released game binary.

The optional animation package uses an exact packing search over
explicit source-bound grants common to all six combat banks. It checks
the logical pose, body-record and attack references and does not infer
ownership from empty-looking bytes. Adjacent grants are separate.
An empty command table consumes no data space. The synthetic D7.L
guard rejects IDs other than 20 before consuming a cursor or event.

## Original diagnostic fixture

- 13 states, 12 commands, eight logical poses, two body-record IDs,
  eight local attack IDs and two unique original synthetic tiles.
- 172 bytes of compressed data and a 276-byte guarded VM helper:
  448 bytes in each of six 464-byte synthetic reservations.
- 24,096 positive original CPU checks across AES and MVS emulator
  profiles, including the previous state/script/collision routes,
  empty-command VM and invalid-fighter guard cases.
- Both corrupt-command negative controls reject as expected.
- Sampled emulator CPU call timings: 464 cycles for idle, 824 for
  the first command, 450 for an empty-command tick and 62 for a
  rejected fighter. Not a complete runtime or WCET bound.
- 406 source tests in 40 scripts pass.

```sh
python3 tools/mame/roster_animation_package_bench.py \
  --mame /usr/games/mame --binutils-prefix m68k-linux-gnu- \
  --bios-dir /path/to/roms --out /path/to/new-joint-animation-bench
```

The previous combat comparator also has optional phase and raster
gates. These reject increased worst-case update gaps, measured IRQ
write latency, floor errors and skipped writes, as well as insufficient
observer coverage. The flags require the relevant observers and do not
relax the older cadence checks. The rejected experimental binaries and
private game traces are not distributed.

This qualification is structural and synthetic. Actual character
resources, verified ownership, native producer integration and a
complete hardware qualification are still required. The published IPS
and character-selection behavior remain unchanged.

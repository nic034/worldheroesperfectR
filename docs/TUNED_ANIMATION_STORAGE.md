# Tuned original animation storage

The original diagnostic animation codec now has an optional tuned layout.
It does not change any production ROM, character selection or native input.
The current legacy and optimized encoders remain available unchanged.

- The hot prefix uses three-byte records (state, event, target), with an
  even-alignment pad only when necessary. The sorted binary-search tail
  retains aligned four-byte records and its original key-order validation.
- A word shift after SWAP extracts the duration without an immediate mask.
  Indexed cue reads use a zeroed scratch register; register/stack and
  carry-flag contracts are checked by independent CPU reference records.
- Candidate selection compares complete tables and assembled helper size.

MAME 0.276 AES/MVS original diagnostic workloads:

| Workload | Previous auto | Tuned |
| --- | ---: | ---: |
| Normal | 660 B | 644 B |
| Maximum 255 commands | 2326 B | 2310 B |
| Empty commands | 146 B | 144 B |
| Single rule | 204 B | 200 B |
| Wide offset fallback | 496 B | 488 B |
| 7 hot rules | 224 B | 214 B |
| 8 hot rules | 228 B | 216 B |
| 9 rules | 286 B | 274 B |

32 runs, 129,936 CPU reference checks, and 170 paired latency samples passed.
No sampled path increased in emulator cycles; reductions reached 40 cycles.
All eight workload key spaces were also checked by the host oracle. These
are sampled CPU call costs, not total-frame or worst-case guarantees.

```sh
python3 tools/mame/roster_animation_performance.py \
  --tuned-comparison --jobs 4 \
  --mame /usr/games/mame --binutils-prefix m68k-linux-gnu- \
  --bios-dir /path/to/roms --out /path/to/new-tuned-bench
python3 tools/build/test_roster_animation_codec.py
```

All fixture graphics, logic, and test records are synthetic. A successful
test or reduced payload does not establish real character resource
ownership, native binding compatibility, or hardware qualification.

# Original fighter graphics budget

Measure caller-authored indexed PNG frames before requesting any physical
sprite addresses. The tool does not read or write a game ROM and does not
grant ownership or activate a character.

```sh
python3 tools/art/fighter_resource_budget.py /path/to/frames/*.png \
  --candidate-ceiling 100 --out /path/to/new-budget.json
python3 tools/art/test_fighter_resource_budget.py
```

The example ceiling is arbitrary. It is an upper bound for screening,
not a verified free-space allocation. Supply individual PNG images in
indexed mode with one identical 16-color RGB palette, color index zero
transparent on the hardware, and dimensions aligned to 16×16 pixels.
The tool rejects incompatible palettes, alpha, geometry and pixel indices
rather than changing the pictures.

The report distinguishes visible tile occurrences, exact deduplicated
tiles and lossless hardware flip deduplication. No external tile reuse is
assumed. It reports new tile payload bytes, not the size of exported ROM
files. The original implementation and its tests use synthetic artwork
only; a five-occurrence original fixture reduces 640 bytes to 128 bytes,
excluding an explicitly transparent cell. Actual savings depend on the
supplied frames.

Native state/collision/command/AI bindings, source-bound reservations,
real character resources and MAME/hardware qualification remain separate
requirements. A fitting arithmetic budget never authorizes activation.

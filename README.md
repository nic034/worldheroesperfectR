# World Heroes Perfect R

A modification of World Heroes Perfect (ADK, 1995) for Neo Geo AES and MVS. WHP R introduces World Heroes 2 Deathmatch, an animated title, 19 selectable fighters and targeted gameplay fixes.

## Release

**[Download Python patcher](patches/WHPR_Patcher.py)** · **[Patch instructions](patches/README.md)** · **[MAME XML](patches/neogeo.xml)**

The supported distribution consists of a 24-component MAME ZIP and a TerraOnion NEO container derived from the same ROM data. Original game ROMs and BIOSes are not included.

## Features

| Area | Implementation |
|---|---|
| Title and menu | Animated replacement title; NORMAL GAME / DEATH MATCH; one or two players, disagreement roulette, timeout and late join |
| Mode-select compatibility | Both players use current BIOS input state; Left/Right and A/B/C/D confirmation |
| Roster | 19 selectable fighters including Zeus, NEO-DIO and Son Gokuu; extended portraits and navigation |
| Deathmatch | Eight WH2 arenas, hazards, raster floor perspective, referee countdown, falls, recovery, 200-count timer, results and bonus |
| AI and audio | Bounded CPU movement, WH2 voice and effects, additional samples and Deathmatch music |
| Gameplay | Targeted recovery changes for Muscle Power, NEO-DIO, Ryoko, Hanzou, Captain Kidd and Jack; Gokuu throw correction |
| Stability | Warm reset bank restoration, MVS round-duration hardening, countdown alignment and end-of-match corner correction |

See the [gameplay reports](docs/ANTI_LOOPS_RYOKO_2026-11-29.md) and [roadmap](docs/SUITE.md). Gameplay test results are revision-specific; normalization does not change gameplay code.

## IPS installation — Windows / Linux

The release patcher accepts the original **WHP.zip**, not a previously patched WHPR archive. It automatically applies the private stock-base IPS stage and the final layout/controller update; no intermediate ROM file is required.

1. Download [WHPR_Patcher.py](patches/WHPR_Patcher.py). Obtain the matching full **WHPR_IPS.zip** from the separately supplied release package and place it at `patches/WHPR_IPS.zip` beside the patcher. The full archive has not been uploaded to this public repository.
2. Put both files in a writable user directory. Install Python 3.9+ with Tkinter.
3. Place your original WHP.zip beside the script or select it with **Browse**. The archive name is case-insensitive; source components are identified by CRC and verified against the patch manifest. Repacked matching ROMs are accepted.
4. Double-click WHPR_Patcher.py and click **PATCH & VERIFY ROM**.
5. On PASS, the script creates the three files in OUT beside the Python script:

```text
OUT/
  whpdm.zip
  neogeo.xml
  WHPR.neo
```

The script validates the 24 intermediate components, 24 final components, MAME XML sizes, offsets, load flags, CRC32 and SHA-1, and the entire NEO SHA-256. It never overwrites existing output or modifies WHP.zip. No administrator rights are normally required; permission errors are reported with instructions to move the tool to a writable directory. Windows UAC is not automatically invoked.

```sh
python patches/WHPR_Patcher.py --apply /path/to/WHP.zip
```

See [patch instructions and private bundle generation](patches/README.md).

## ROM architecture

| Region | Files | File size | Region size | Layout |
|---|---|---:|---:|---|
| P | whpr-p1.p1, whpr-p2.p2 | 2 MiB / 7 MiB | 9 MiB | Linear chip order, load16_word_swap |
| S | whpr-s1.s1 | 128 KiB | 128 KiB | Offset 0 |
| M | whpr-m1.m1 | 256 KiB | 256 KiB | Offset 0 |
| V | whpr-v1.v1 through whpr-v4.v4 | 2 MiB each | 8 MiB | Contiguous, offsets 0, 0x200000, 0x400000, 0x600000 |
| C | whpr-c1.c1 through whpr-c16.c16 | 4 MiB each | 64 MiB | Eight even/odd interleaved pairs, load16_byte |

The 68000 has a 1 MiB fixed program window and a 1 MiB banked window at 0x200000–0x2FFFFF. The bank register is at 0x2FFFF0. P1 contains the fixed window and selector-zero bank; P2 contains seven additional banks. Selector values 0–7 are retained. The NEO P payload uses chip byte order, not an additional word swap.

| C-ROM pair | Even lane base | Combined size |
|---|---:|---:|
| C1 / C2 | 0x0000000 | 8 MiB |
| C3 / C4 | 0x0800000 | 8 MiB |
| C5 / C6 | 0x1000000 | 8 MiB |
| C7 / C8 | 0x1800000 | 8 MiB |
| C9 / C10 | 0x2000000 | 8 MiB |
| C11 / C12 | 0x2800000 | 8 MiB |
| C13 / C14 | 0x3000000 | 8 MiB |
| C15 / C16 | 0x3800000 | 8 MiB |

Each odd lane starts at base + 1. All sprite addresses remain unchanged; unoccupied space is explicitly zero-filled. The C region is exactly 0x4000000 bytes. The matching software list specifies every file size, offset, CRC32 and SHA-1.

### MAME

Keep the generated ZIP and XML together in a separate directory. Supply your own matching BIOS archive. Do not overwrite the installed MAME software list.

```sh
mame -hashpath OUT -rompath 'OUT;bios' -verifysoftware neogeo
mame aes -bios unibios40 -cart whpdm -hashpath OUT -rompath 'OUT;bios'
mame neogeo -bios unibios40 whpdm -hashpath OUT -rompath 'OUT;bios'
```

### NeoSD / Geolith / MiSTer

The patcher automatically creates `OUT/WHPR.neo`. To export a separately compiled set, use `tools/build/export_rom.py`.

Use `OUT/WHPR.neo`. The NEO v1 header is 4096 bytes, followed by P, S, M, V1, V2 and C, with declared sizes 0x900000, 0x20000, 0x40000, 0x800000, 0 and 0x4000000. Total: 85,331,968 bytes. For MiSTer, a suitable 128 MiB SDRAM configuration is recommended. Container layout and payload are verified; Geolith execution and NeoSD/MiSTer hardware remain unqualified.

## Build from source

Linux or WSL recommended. Supply your own WHP, WH2 and Neo Geo BIOS archives, and approved title artwork at `assets/approved_title.png` or via `WHPR_TITLE_PNG`.

```sh
sudo apt install binutils-m68k-linux-gnu z80asm python3 python3-pip mame
python3 -m pip install capstone Pillow
python3 tools/build/prepare_inputs.py /path/wh2.zip /path/whp.zip /path/neogeo.zip work
bash tools/build/prepare_captures.sh work
bash tools/build/rebuild.sh --check work
bash tools/build/rebuild.sh work build-stage
python3 tools/build/mkips.py xml build-stage/whpdm.zip build-stage/neogeo.xml
python3 tools/build/export_rom.py build-stage/whpdm.zip build-stage/neogeo.xml normalized
```

Distribute only the normalized output. The intermediate build directory and its raster symbol map remain internal to the build/qualification workflow. Generate fresh hashes for each revision. Do not replace the internal build software list with the distribution list.

## Validation

| Check | Status |
|---|---|
| Updated patcher | 11 automated tests passed; verified intermediate-to-final reconstruction matches all 24 ROMs, XML and NEO exactly. Stock-WHP end-to-end reconstruction and MAME 0.276 audit passed. |
| MAME 0.276 audit and AES/MVS startup | PASS |
| Program banking | All eight 1 MiB windows verified |
| Deathmatch arenas | Eight stage IDs, forced selection; comparative snapshots identical |
| Match outcomes | Eight targeted scenarios, including RAM fixtures |
| Fighter matchups | 16 targeted two-player comparisons; 722 ordered scenarios are required for full coverage |
| Audio | One run-to-run discrepancy reproduced on both builds; not universally bit-deterministic |
| Special moves, transformations, infinite loops | Exhaustive qualification remains open |
| Mode-select input regression | 11 MAME scenarios passed, including 10 simulated missing BIOS edge cases and staggered P1/P2 confirmation |
| NeoSD / Geolith / MiSTer runtime | User verified the direction-only Geolith fix; final ABCD correction and physical hardware still require confirmation |

See the [normalization validation report](docs/NORMALIZATION_VALIDATION_2026-11-29.md). Retain original dumps and BIOSes privately. Historical reports are retained for traceability, not as guarantees about the current release.

### Release integrity

- P2 CRC32: `627a80ca`; SHA-1: `3d67d32c7e222480e18bd33f6fe61b45c95fbf7c`.
- NEO payload file SHA-256: `d652bf829dcc2e1f0be6058e6b36df7b5b6d355cd210e8d5d3d218683c448514`.
- See [mode-select input qualification](docs/MODE_SELECT_INPUT.md). Keep `neogeo.xml` and `whpdm.zip` unchanged for the MAME software list. Internal build templates remain separate from the release XML.

## Stock-ROM reconstruction confirmation

The exact owner-supplied stock WHP.zip (SHA-256 `31bb8485e4827cfb2f8cef37408fb2ddfa81e3241d30358020affa3be0d419d2`) has now been tested from a different working directory. All 24 intermediate and 24 final components passed verification, all final ROM members and XML match the release byte for byte, the generated NEO SHA-256 is `d652bf829dcc2e1f0be6058e6b36df7b5b6d355cd210e8d5d3d218683c448514`, and MAME 0.276 reports the software set is good. Native Windows UAC remains untested.

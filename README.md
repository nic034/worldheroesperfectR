# World Heroes Perfect R

A modification of World Heroes Perfect (ADK, 1995) for Neo Geo AES and MVS. WHP R introduces World Heroes 2 Deathmatch, an animated title, 19 selectable fighters and targeted gameplay fixes.

## Normalized release

**[Download IPS patch](patch%20ips/WHPR_IPS_normalized.zip)** · **[Python GUI patcher](patch%20ips/whpr_patcher.py)** · **[MAME XML](patch%20ips/neogeo.xml)**

The supported distribution consists of a 24-component MAME ZIP and a TerraOnion NEO container derived from the same ROM data. Original game ROMs and BIOSes are not included.

## Features

| Area | Implementation |
|---|---|
| Title and menu | Animated replacement title; NORMAL GAME / DEATH MATCH; one or two players, disagreement roulette, timeout and late join |
| Roster | 19 selectable fighters including Zeus, NEO-DIO and Son Gokuu; extended portraits and navigation |
| Deathmatch | Eight WH2 arenas, hazards, raster floor perspective, referee countdown, falls, recovery, 200-count timer, results and bonus |
| AI and audio | Bounded CPU movement, WH2 voice and effects, additional samples and Deathmatch music |
| Gameplay | Targeted recovery changes for Muscle Power, NEO-DIO, Ryoko, Hanzou, Captain Kidd and Jack; Gokuu throw correction |
| Stability | Warm reset bank restoration, MVS round-duration hardening, countdown alignment and end-of-match corner correction |

See the [gameplay reports](docs/ANTI_LOOPS_RYOKO_2026-11-29.md) and [roadmap](docs/SUITE.md). Gameplay test results are revision-specific; normalization does not change gameplay code.

## IPS installation — Windows / Linux

1. Download the [IPS ZIP](patch%20ips/WHPR_IPS_normalized.zip) and [patcher](patch%20ips/whpr_patcher.py) into the same directory. Do not extract the patch ZIP.
2. Install Python 3.9+ with Tkinter. No third-party Python modules are required.
3. Double-click `whpr_patcher.py`. Select the matching compiled WHP R source ZIP, the IPS bundle and a fresh output directory.
4. Click **PATCH & VERIFY ROM**. The patcher validates the source SHA-256 and the reconstructed components against the manifest and MAME XML.
5. On PASS, use the generated `whpdm.zip` and `neogeo.xml`. The source ZIP remains unchanged.

Required exact compiled WHP R source ZIP SHA-256:

`b801cdb6532dfdb288198789feb647f8d85bc59196d20fcd676edcdeb96c1f4b`

Patch ZIP SHA-256:

`5da0310ebe25908f630216b459a2c9cd2c1119f56720c4787456894f1f3e62c1`

The patch is a source-dependent normalization migration, not a stock WHP-to-WHP R gameplay patch. The public bundle contains 14 standard IPS extension records plus a 24-file source-slice recipe. The supplied patcher assembles each source before applying IPS. No commercial ROM payload is included. A different source revision or repacked ZIP is rejected. See [detailed patch instructions](patch%20ips/README.md).

```sh
python "patch ips/whpr_patcher.py" --apply /path/to/source/whpdm.zip "patch ips/WHPR_IPS_normalized.zip" normalized
```

## Normalized ROM architecture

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

Keep the normalized ZIP and XML together in a separate directory. Supply your own matching BIOS archive. Do not overwrite the installed MAME software list.

```sh
mame -hashpath normalized -rompath 'normalized;bios' -verifysoftware neogeo
mame aes -bios unibios40 -cart whpdm -hashpath normalized -rompath 'normalized;bios'
mame neogeo -bios unibios40 whpdm -hashpath normalized -rompath 'normalized;bios'
```

### NeoSD / Geolith / MiSTer

Create the `.neo` file from the verified MAME output:

```sh
python tools/build/normalize_whpr.py normalized/whpdm.zip normalized/neogeo.xml neo-export
```

Use `neo-export/WHPDM_normalized.neo`. The NEO v1 header is 4096 bytes, followed by P, S, M, V1, V2 and C, with declared sizes 0x900000, 0x20000, 0x40000, 0x800000, 0 and 0x4000000. Total: 85,331,968 bytes. For MiSTer, a suitable 128 MiB SDRAM configuration is recommended. Container layout and payload are verified; Geolith execution and NeoSD/MiSTer hardware remain unqualified.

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
python3 tools/build/normalize_whpr.py build-stage/whpdm.zip build-stage/neogeo.xml normalized
```

Distribute only the normalized output. The intermediate build directory and its raster symbol map remain internal to the build/qualification workflow. Generate fresh hashes for each revision. Do not replace the internal build software list with the distribution list.

## Validation

| Check | Status |
|---|---|
| IPS reconstruction | 24/24 components byte-identical, XML identical |
| MAME 0.276 audit and AES/MVS startup | PASS |
| Program banking | All eight 1 MiB windows verified |
| Deathmatch arenas | Eight stage IDs, forced selection; comparative snapshots identical |
| Match outcomes | Eight targeted scenarios, including RAM fixtures |
| Fighter matchups | 16 targeted two-player comparisons; 722 ordered scenarios are required for full coverage |
| Audio | One run-to-run discrepancy reproduced on both builds; not universally bit-deterministic |
| Special moves, transformations, infinite loops | Exhaustive qualification remains open |
| NeoSD / Geolith / MiSTer runtime | Not certified |

See the [normalization validation report](docs/NORMALIZATION_VALIDATION_2026-11-29.md). Retain original dumps and BIOSes privately. Historical reports are retained for traceability, not as guarantees about the current release.

# World Heroes Perfect R

A modification of World Heroes Perfect (ADK, 1995) for Neo Geo AES and MVS. WHP R introduces World Heroes 2 Deathmatch, an animated title, 19 selectable fighters and targeted gameplay fixes.

## Release

**[Download the full IPS kit](patches/WHPR_IPS.zip)** · **[Download Python patcher](patches/WHPR_Patcher.py)** · **[Patch instructions](patches/README.md)** · **[MAME XML](patches/neogeo.xml)** · **[P1 update](patches/WHPR_IPS.ips)**

Stock-ROM installation requires your original `WHP.zip` and the [full IPS kit](patches/WHPR_IPS.zip). The kit includes both corrected IPS stages, the Python patcher, the MAME XML and installation instructions. The current patcher accepts both published bundle revisions. For the older revision, it can use the optional `WHPR_IPS.ips` file or its identical built-in copy to restore seven P1 corrections. Both routes produce the same ROM components, MAME XML and NEO image. See [release restoration and checksums](docs/RELEASE_RESTORATION.md).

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

### Additions in detail

- Animated replacement title, dedicated sprite/palette handling and cleanup, 296-frame cycle with 12-frame shine.
- Native WH2 MODE SELECT port: solo and versus selection, disagreement roulette, timeout and late join.
- 19 fighters including Zeus, NEO-DIO and Son Gokuu, extended portraits and cursor navigation.
- Eight WH2 Deathmatch arenas (IDs 0x15–0x1C; banks 2,3,4,5,6,7,6,2). Shared life bar, life transfer, timer 200, referee, falls, recovery and bonuses. Saw, spikes, explosions, electricity, boundary movement and water-stage sliding.
- WHP AI with Deathmatch-specific movement restrictions; native PRNG arena selection for unlocked fighters.
- Expanded Z80 sound engine, WH2 voices and SSG effects, additional V4 samples and Deathmatch music. WHP selection music remains.
- Warm-reset bank restoration, Gokuu throw guard correction, title/FIX text improvements, countdown alignment and crossed-fighter corner handling. Prior tests are revision-specific; visual clipping remains open.
- Geolith input fix for both players: BIOS current-state bytes 0x10FD96/0x10FD9C, all four buttons validate; P2 remains unchanged by the current update.

### Restored corrections

Seven source-level fixes were missing from the previous distribution; they are now verified present in reconstructed P1 (31 changed bytes, other 23 ROMs unchanged).

| Correction | CPU address | Change | Historical test |
| --- | --- | --- | --- |
| MVS duration | `0x10C00 / 0x4D7DE` | Reject values >99; valid values unchanged | [Report](docs/KNOWN_BUGS_2026-11-29.md) |
| Jack dash LK | `0xC4D0E` | 1 to 5 recovery frames | [Report](docs/ANTI_LOOPS_2026-11-29.md) |
| Captain Kidd HP/HK hop | `0xAF8E0` | 0705 to 0C05; +5 landing frames | [Report](docs/ANTI_LOOPS_KIDD_2026-11-29.md) |
| Hanzou grounded ABC | `0x79452/82/B2/E4` | 8 to 12 frames in each pose | [Report](docs/ANTI_LOOPS_HANZOU_2026-11-29.md) |
| Muscle Power weak Lariat | `0x82916` | 5 to 9 pre-cancel frames | [Report](docs/ANTI_LOOPS_RECOVERY_2026-11-29.md) |
| NEO-DIO aerial HK | `0xD5E5C` | Landing script 0x19 to 0x1A | [Report](docs/ANTI_LOOPS_SIDES_2026-11-29.md) |
| Ryoko dash crouching MP | `0xA93BE` | 0 to 4 recovery frames | [Report](docs/ANTI_LOOPS_RYOKO_2026-11-29.md) |

The timer and selector have been retested on the restored release. Anti-loop reports above describe earlier behavioural trials; a fresh complete replay is still required. No global combo limit is imposed.

## IPS installation — Windows / Linux

The release patcher accepts the original **WHP.zip**, not a previously patched WHPR archive. It automatically applies the stock-base IPS stage and the final layout/controller update; no intermediate ROM file is required.

1. Install Python 3.9 or later. The graphical interface requires Tkinter.
2. Download [`WHPR_IPS.zip`](patches/WHPR_IPS.zip) and extract `WHPR_Patcher.py` beside the ZIP in a writable directory. Leave the two IPS stages and manifest inside the ZIP.
3. Place your original `WHP.zip` beside the script or select it with **Browse**. The filename is case-insensitive. A repacked archive works if its ROM components match the manifest.
4. Double-click `WHPR_Patcher.py` and click **PATCH & VERIFY ROM**.
5. On PASS, find the three verified files in `OUT` beside the script.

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

See [patch instructions and troubleshooting](patches/README.md).

## IPS source and target structure

The verified original WHP.zip contains 14 ROM members. The source is matched by component CRC32, not ZIP metadata.

| Stock WHP.zip member | Bytes | CRC32 |
| --- | --- | --- |
| `090-p1.rom` | 2,097,152 | `afaa4702` |
| `090-s1.rom` | 131,072 | `174a880f` |
| `090-m1.rom` | 131,072 | `28065668` |
| `090-v1.rom` | 2,097,152 | `30cf2709` |
| `090-v2.rom` | 2,097,152 | `b6527edd` |
| `090-v3.rom` | 2,097,152 | `1908a7ce` |
| `090-c1.rom` | 4,194,304 | `aecd5bb1` |
| `090-c2.rom` | 4,194,304 | `7566ffc0` |
| `090-c3.rom` | 4,194,304 | `52ac82aa` |
| `090-c4.rom` | 4,194,304 | `e55832d1` |
| `090-c5.rom` | 4,194,304 | `b3b49535` |
| `090-c6.rom` | 4,194,304 | `360f3799` |
| `090-c7.rom` | 2,097,152 | `59d97215` |
| `090-c8.rom` | 2,097,152 | `fc092367` |

The full patch ZIP contains `base.zip` (19 IPS files plus manifest, XML and empty base), `final.zip` (16 IPS files plus manifest, XML and empty base), and `release.json` with SHA-256 hashes for the two stages. The first stage reconstructs 24 intermediate components. The second reorders the two P1 halves, assembles sprite slices, pads the C region to 64 MiB and applies program deltas. When the original bundle matches its exact SHA-256, the patcher can then apply the standalone P1 delta `WHPR_IPS.ips` or its built-in copy.

| Final ROM | Bytes | Offset in region | CRC32 | Load |
| --- | --- | --- | --- | --- |
| `whpr-p1.p1` | 2,097,152 | `0x0` | `1c179c73` | load16_word_swap |
| `whpr-p2.p2` | 7,340,032 | `0x200000` | `627a80ca` | load16_word_swap |
| `whpr-s1.s1` | 131,072 | `0x0` | `4a2b507a` | linear |
| `whpr-m1.m1` | 262,144 | `0x0` | `01b86a05` | linear |
| `whpr-v1.v1` | 2,097,152 | `0x0` | `30cf2709` | linear |
| `whpr-v2.v2` | 2,097,152 | `0x200000` | `b6527edd` | linear |
| `whpr-v3.v3` | 2,097,152 | `0x400000` | `1908a7ce` | linear |
| `whpr-v4.v4` | 2,097,152 | `0x600000` | `c3492a4a` | linear |
| `whpr-c1.c1` | 4,194,304 | `0x0` | `cd30ed9b` | load16_byte |
| `whpr-c2.c2` | 4,194,304 | `0x1` | `10eed5ee` | load16_byte |
| `whpr-c3.c3` | 4,194,304 | `0x800000` | `d5d5d9b8` | load16_byte |
| `whpr-c4.c4` | 4,194,304 | `0x800001` | `742a649a` | load16_byte |
| `whpr-c5.c5` | 4,194,304 | `0x1000000` | `b009bbbf` | load16_byte |
| `whpr-c6.c6` | 4,194,304 | `0x1000001` | `1fb8f781` | load16_byte |
| `whpr-c7.c7` | 4,194,304 | `0x1800000` | `26749767` | load16_byte |
| `whpr-c8.c8` | 4,194,304 | `0x1800001` | `4dc96b24` | load16_byte |
| `whpr-c9.c9` | 4,194,304 | `0x2000000` | `88e6c759` | load16_byte |
| `whpr-c10.c10` | 4,194,304 | `0x2000001` | `d463be19` | load16_byte |
| `whpr-c11.c11` | 4,194,304 | `0x2800000` | `438ff3bd` | load16_byte |
| `whpr-c12.c12` | 4,194,304 | `0x2800001` | `e69bf203` | load16_byte |
| `whpr-c13.c13` | 4,194,304 | `0x3000000` | `1147406a` | load16_byte |
| `whpr-c14.c14` | 4,194,304 | `0x3000001` | `1147406a` | load16_byte |
| `whpr-c15.c15` | 4,194,304 | `0x3800000` | `1147406a` | load16_byte |
| `whpr-c16.c16` | 4,194,304 | `0x3800001` | `1147406a` | load16_byte |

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

The NEO v1 header is 4096 bytes, followed by P, S, M, V1, V2 and C, with declared sizes 0x900000, 0x20000, 0x40000, 0x800000, 0 and 0x4000000. The complete file is 85,331,968 bytes. For MiSTer, a suitable 128 MiB SDRAM configuration is recommended. Container layout and payload are verified. The final Geolith selector and NeoSD/MiSTer hardware are still awaiting runtime qualification.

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
| Stock-ROM reconstruction | The external `WHPR_IPS.ips`, built-in update and corrected-bundle paths produce identical content for all 24 ROMs, identical XML and identical NEO images. An invalid external IPS is rejected on the original-bundle path. |
| Corrected release in MAME 0.276 | The software audit passed in the release qualification. Six timer values and 11 mode-select scenarios were tested. |
| Historical normalization comparison | All eight bank windows, eight forced Deathmatch arenas, eight targeted match outcomes and 16 two-player scenarios were checked. One audio comparison varied between repeated runs on both builds. |
| Special moves, transformations, infinite loops | Exhaustive qualification remains open |
| NeoSD / Geolith / MiSTer runtime | The direction-only Geolith change was confirmed. The final A/B/C/D correction and physical hardware still require confirmation. |

See the [release restoration report](docs/RELEASE_RESTORATION.md), [patcher validation history](docs/PATCHER_VALIDATION.md) and [normalization validation report](docs/NORMALIZATION_VALIDATION_2026-11-29.md).

### Release integrity

- SHA-256 of `WHPR.neo` — `b13404f33d57010e0d5f7d99f53cfa37c36cc6ca87c6451ba76bd007968162d9`.
- See the [checksum table](docs/RELEASE_RESTORATION.md#checksums) for both full IPS bundles, the optional `WHPR_IPS.ips` and the P1/P2 ROMs.

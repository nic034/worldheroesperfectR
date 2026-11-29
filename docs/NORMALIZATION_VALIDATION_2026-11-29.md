# Normalized layout validation — 2026-11-29

Review candidate based on the owner-supplied WHPDM ZIP (SHA-256 b801cdb6532dfdb288198789feb647f8d85bc59196d20fcd676edcdeb96c1f4b). This input is not the same hash as the earlier qualified stock-source IPS build. No gameplay code changed.

- Normalized NEO SHA-256: e3809e26dd1019d9b281b57d3c65755abec78bf0cc38152e350dd21197c3f819.
- Source and normalized set: all original graphic addresses, P/S/M/V payloads preserved; extra 20 MiB C padding is zero; MAME 0.276 software audit passed.
- Banking: all eight selector values at 0x2FFFF0; eight 1 MiB reads match the CPU-order program data, in both builds.
- Deathmatch: stage IDs 0x15–0x1C forced through the existing test hook; eight pairs of runs, 104/104 snapshots identical, active bank and timer traces identical, PCM identical. This does not prove every hazard interaction.
- Match outcomes: eight pairs of runs (P1 KO, P2 KO, double KO via life fixture, natural timer expiry in both modes); traces, 62 snapshots and PCM identical. In DM, equal-life expiry produces result 3. Not all natural KO/unequal timeout routes were exercised.
- 16 two-player scenarios: both sides of Zeus/Gokuu, NEO-DIO/Ryofu, Muscle/Ryofu, Ryoko/Kidd in NORMAL and DEATHMATCH (test fixture selects fighter IDs, controls through player ports). 240 active frames per scenario, 48 snapshots identical. 15 PCM comparisons matched. One NORMAL Ryoko/Kidd comparison had two different PCM hashes; isolated repeat exchanged the same hashes between builds, indicating run variability rather than a demonstrated layout-specific difference. Audio is not universally bit-deterministic.
- Earlier 18-fighter solo sweep is not a full two-player qualification. There are 19 selectable fighters (including Zeus), 361 ordered matchups per mode including mirrors, 722 total; only 16 targeted two-player scenarios in this campaign.
- The historical anti-loop reports concern other binaries; their results are not asserted as a fresh exhaustive validation of the supplied ROM. Special moves, all transformations, all documented loops and all ordered pairs remain open.
- IPS migration pack: 15 patches, 24 members; round-trip with GUI patcher CLI reproduced every normalized component byte for byte. Source is the exact preceding WHPDM ZIP; no original stock WHP ZIP was available for the stock-source pack.
- NEO image structure and payload verified against supplied NEO and normalized MAME set; independent Lithogen/Geolith execution unavailable, physical NeoSD/MiSTer tests outstanding. 64 MiB C region plus P/FIX requires a suitable 128 MiB MiSTer SDRAM module. Container format compliance is not a hardware boot test.

Retain the original sparse set and existing build XML as the reference. No ROM or binary IPS data is committed.

## Public migration pack

The published `patch ips/WHPR_IPS_normalized.zip` contains only source recipes, checksums, XML and 14 zero-extension IPS records, not ROM data. The current GUI/CLI patcher reconstructs the normalized set from the exact compiled source ZIP. A fresh local CLI run reproduced all 24 components and the XML byte for byte. The earlier local 15-patch pack described above is not the public download.

## Release update

The current release supersedes the original normalization candidate with the eight-byte mode-select correction. See [MODE_SELECT_INPUT.md](MODE_SELECT_INPUT.md). The current files are in `patches/`.

The migration pack descriptions above are historical. The current stock-source package and restored P1 are documented in [release restoration](RELEASE_RESTORATION.md).

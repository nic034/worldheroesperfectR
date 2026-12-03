# Stock-ROM patcher validation history

Download the [complete IPS kit](../patches/WHPR_IPS.zip) and follow the [installation guide](../patches/README.md). Current and historical fingerprints are recorded in [release restoration](RELEASE_RESTORATION.md).

## Repacked Zeus Saturn kit

The patch directory contains the ZIP, the standalone patcher, the MAME XML and the installation README. The standalone patcher and XML match the copies in the bundle. The base and final archives match the SHA-256 values in `release.json`. All 19 base IPS files and 16 final IPS files match their declared sizes.

The extracted patcher rebuilt all 24 ROM components from stock WHP and generated the same XML and NEO as the Zeus Saturn release. MAME 0.276 accepted the generated software set. The test also verified rejection of a mismatched bundled XML, protection of existing output files, and compatibility with the earlier NeoSD playtest kit. [Checksums](RELEASE_RESTORATION.md#zeus-saturn-and-mode-select-audio).

## Zeus Saturn kit verification

| Check | Result |
|---|---|
| Patch folder | One IPS ZIP, one standalone patcher, one MAME XML and the installation README. |
| Internal stages | The 19 base IPS files and 16 final IPS files are present. Both stage hashes match the manifest. |
| Published copies | The standalone patcher and XML match the copies in the kit. The two internal XML copies match each other. |
| Stock reconstruction | The extracted patcher reconstructed 24 components. Its XML and NEO match the tested release. |
| MAME software audit | MAME 0.276 accepted `neogeo:whpdm` from the generated ZIP and XML. |

The CLI checks used the stock `WHP.zip` and Linux. [Current checksums](RELEASE_RESTORATION.md#zeus-saturn-and-mode-select-audio).

## SCB1 v2 kit verification

| Check | Result |
|---|---|
| Kit contents | Both IPS stages, the release manifest, the patcher, the MAME XML and the installation instructions are present. The staged IPS sizes and SHA-256 values match their manifests. |
| Stock ROM, command line | `WHPR_Patcher.py --apply` reconstructed all 24 ROM members from original `WHP.zip`. Each member matched the tested SCB1 v2 build. The generated NEO and XML matched byte for byte. |
| Stock ROM, graphical interface | In Tk on Linux with a virtual display, **PATCH & VERIFY ROM** reported PASS. The same 24 MAME components, matching XML and verified NEO appeared in `OUT`. |
| Output protection | A second application left the three existing outputs intact. A modified second IPS archive failed the integrity check and produced no ROM files. |
| MAME software audit | MAME 0.276 accepted the newly generated software set. |
| Historical compatibility | The updated patcher applied the earlier title-reveal ZIP and reproduced its recorded NEO SHA-256. |

The kit's patcher and software list match the separate copies in `patches/`. The directory contains the ZIP, one patcher, the MAME XML and its README. See the [SCB1 v2 checksums and test scope](RELEASE_RESTORATION.md#scb1-v2-raster-release).

## Title-reveal kit verification

The published kit at `f15ae0d` passed these checks on 30 November 2026.

| Check | Result |
|---|---|
| ZIP integrity and manifests | Both internal stage hashes match `release.json`. All 19 base IPS files and 16 final IPS files are present and match the sizes declared in their manifests. |
| Published copies | The standalone patcher matches the copy in the kit byte for byte. The standalone MAME XML matches both the top-level kit XML and the copy in `final.zip`. |
| Stock-ROM reconstruction | The extracted patcher installed from the original `WHP.zip` on Linux. All 24 output ROM members and the generated XML and NEO match the MAME-qualified build byte for byte. |
| MAME software audit | MAME 0.276 reports `romset neogeo:whpdm is good` for the newly generated files. |
| Existing output | A second application is rejected and all three existing files retain their SHA-256. |
| Damaged stage | A modified `final.zip` fails the bundle integrity check before any ROM output is written. |

GUI and CLI call the same patch function. The checks above used the Linux CLI. See the [title-reveal release tests](RELEASE_RESTORATION.md#title-reveal-release) for AES and MVS runtime coverage.

## Initial stock-ROM patcher tests

The initial patcher used two stages and wrote `whpdm.zip`, `neogeo.xml` and `WHPR.neo` to `OUT`. Its 29-byte P1 update and eight-byte P2 SELECT correction reproduced the build distributed at that time. The 24 ROMs and NEO matched byte for byte. The NEO manufacturer field starts at offset 77.

The first Linux run passed 11 tests with a fixture and simulated permission denial. The source archive was unavailable for that run.

## Follow-up stock-ROM verification

A later Linux run used the original `WHP.zip` with SHA-256 `31bb8485e4827cfb2f8cef37408fb2ddfa81e3241d30358020affa3be0d419d2` and launched the patcher from a different working directory. All 24 intermediate and 24 final components passed verification. The generated NEO SHA-256 for that earlier build was `d652bf829dcc2e1f0be6058e6b36df7b5b6d355cd210e8d5d3d218683c448514`. MAME 0.276 accepted the software set. Native Windows UAC testing remains open.

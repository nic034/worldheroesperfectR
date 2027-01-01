#!/usr/bin/env python3
"""Audit the checked-out WHPR release, optionally rebuild it from stock ROMs."""
import argparse
import hashlib
import io
import json
import runpy
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from jump_direction import CORRECTED, DECODER, verify_stock
from preview_rom import word_swap

ROOT = Path(__file__).resolve().parents[2]
PATCHES = ROOT / "patches"
API = runpy.run_path(str(PATCHES / "WHPR_Patcher.py"))


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_archive(z):
    names = z.namelist()
    check(len(names) == len(set(names)), "Duplicate ZIP entries")
    check(z.testzip() is None, "ZIP CRC failure")
    return set(names)


def ips_records(raw):
    check(raw[:5] == b"PATCH", "IPS magic")
    p = 5
    while True:
        check(p + 3 <= len(raw), "Missing IPS EOF")
        field = raw[p:p+3]
        p += 3
        if field == b"EOF":
            check(len(raw)-p in (0, 3), "Invalid IPS EOF trailer")
            return
        offset = int.from_bytes(field, "big")
        check(p+2 <= len(raw), "Truncated IPS size")
        size = int.from_bytes(raw[p:p+2], "big")
        p += 2
        if size:
            p += size
        else:
            check(p+3 <= len(raw), "Truncated IPS RLE")
            size = int.from_bytes(raw[p:p+2], "big")
            check(size > 0, "Empty IPS RLE")
            p += 3
        check(p <= len(raw) and offset+size <= 1 << 24, "IPS record out of range")


def stage(data, expected_hash):
    check(sha(data) == expected_hash, "Stage SHA-256 mismatch")
    with ZipFile(io.BytesIO(data)) as z:
        names = read_archive(z)
        entries = json.loads(z.read("manifeste.json"))
        by_name = {e["cible"]: e for e in entries}
        check(len(entries) == len(by_name) == 24, "Expected 24 unique chips")
        ips = set()
        for e in entries:
            API["wanted"](e)
            if e["ips"] is not None:
                check(e["ips"] not in ips, "Duplicate IPS reference")
                ips.add(e["ips"])
                raw = z.read(e["ips"])
                check(len(raw) == e["ips_taille"], "IPS length mismatch")
                ips_records(raw)
        check({n for n in names if n.endswith(".ips")} == ips, "Unreferenced IPS")
        return by_name, len(ips), z.read("neogeo.xml") if "neogeo.xml" in names else None


def audit():
    path = PATCHES / "WHPR_IPS.zip"
    published_files = (path.name, "WHPR_Patcher.py", "neogeo.xml")
    published_hashes = {name: sha((PATCHES / name).read_bytes()) for name in published_files}
    checksums = [f"{digest}  {name}" for name, digest in published_hashes.items()]
    check((PATCHES / "SHA256SUMS").read_text(encoding="ascii").splitlines() == checksums,
          "Published patch file checksum mismatch in patches/SHA256SUMS")
    with ZipFile(path) as z:
        names = read_archive(z)
        check(names == {"base.zip", "final.zip", "release.json", "WHPR_Patcher.py",
                        "neogeo.xml", "README.txt", API['NEOSD_PATCH']}, "Unexpected release ZIP contents")
        for n in ("WHPR_Patcher.py", "neogeo.xml"):
            check(z.read(n) == (PATCHES / n).read_bytes(), "Published copy mismatch: " + n)
        meta = json.loads(z.read("release.json"))
        check(meta["format"] == "whpr-stock-v1", "Invalid format")
        c32 = meta['neosd_c32']
        overlay = z.read(API['NEOSD_PATCH'])
        check(sha(overlay) == c32['ips_sha256'], 'NeoSD C32 overlay checksum mismatch')
        ips_records(overlay)
        base, bc, _ = stage(z.read("base.zip"), meta["base_sha256"])
        final, fc, xml = stage(z.read("final.zip"), meta["final_sha256"])
        check(xml == z.read("neogeo.xml"), "Final XML mismatch")
        expected, groups = API["layout"](xml)
        check(API["standard_mame_xml"](xml) == xml, "MAME slot=rom is missing")
        check(set(final) == set(expected), "Manifest/XML membership mismatch")
        for n, e in final.items():
            check(API["wanted"](e) == expected[n], "Manifest/XML fingerprint mismatch: " + n)
            total = 0
            for part, offset, length in e["source_parts"]:
                check(type(offset) is int and type(length) is int and offset >= 0 and length >= 0,
                      "Invalid source slice")
                check((part is None and offset == 0) or
                      (part in base and offset+length <= base[part]["cible_taille"]), "Source slice outside base")
                total += length
            check(total <= expected[n][0], "Source length exceeds target")
        p1, p2 = (expected[n] for n in groups[0])
        check(p1[0] == 2 << 20 and p2[0] == 6 << 20, "Not compact P1/P2")
        check(API["COMPACT_RELEASES"].get((p1, p2)) == meta["neo_sha256"], "Unexpected compact release")
        expected_c32 = {
            API["DEATH_MATCH_HUD_NEO_SHA256"]: API["DEATH_MATCH_HUD_C32_SHA256"],
            API["JUNGLE_RASTER_NEO_SHA256"]: API["JUNGLE_RASTER_C32_SHA256"],
            API["TURBO_NEO_SHA256"]: API["TURBO_C32_SHA256"],
            API["JUNGLE_IRQ_NEO_SHA256"]: API["JUNGLE_IRQ_C32_SHA256"],
            API["SAW_RASTER_NEO_SHA256"]: API["SAW_RASTER_C32_SHA256"],
            API["WATER_RASTER_NEO_SHA256"]: API["WATER_RASTER_C32_SHA256"],
            API["LATE_ARENA_RASTER_NEO_SHA256"]: API["LATE_ARENA_RASTER_C32_SHA256"],
            API["JUMP_DIRECTION_NEO_SHA256"]: API["JUMP_DIRECTION_C32_SHA256"],
            API["JUNGLE_FLOOR_NEO_SHA256"]: API["JUNGLE_FLOOR_C32_SHA256"],
            API["JUNGLE_FLOOR_V2_NEO_SHA256"]: API["JUNGLE_FLOOR_V2_C32_SHA256"],
            API["RESIDUAL_ARENA_NEO_SHA256"]: API["RESIDUAL_ARENA_C32_SHA256"],
            API["OIL_GUARD_NEO_SHA256"]: API["OIL_GUARD_C32_SHA256"],
            API["COMBINED_NEO_SHA256"]: API["COMBINED_C32_SHA256"],
            API["GEOLITH_FIX_NEO_SHA256"]: API["GEOLITH_FIX_C32_SHA256"],
            API["DM_PALETTE_NEO_SHA256"]: API["DM_PALETTE_C32_SHA256"],
            API["QUOTE_MARGIN_NEO_SHA256"]: API["QUOTE_MARGIN_C32_SHA256"],
            API["CPU_RECOVERY_NEO_SHA256"]: API["CPU_RECOVERY_C32_SHA256"],
        }.get(meta["neo_sha256"])
        if expected_c32 is not None:
            m1 = API["GEOLITH_FIX_M1"] if meta["neo_sha256"] in (API["GEOLITH_FIX_NEO_SHA256"], API["DM_PALETTE_NEO_SHA256"], API["QUOTE_MARGIN_NEO_SHA256"], API["CPU_RECOVERY_NEO_SHA256"]) else API["DEATH_MATCH_HUD_M1"]
            check(expected[groups[2][0]] == m1, "Unexpected Death Match M1")
            check(c32["neo_sha256"] == expected_c32, "Unexpected Death Match C32 hash")
    for doc in (ROOT / "README.md", PATCHES / "README.md", ROOT / "docs/PATCHER_VALIDATION.md"):
        check(doc.is_file() and "WHPR_IPS.zip" in doc.read_text(encoding="utf-8"), "Missing release documentation")
    digest = published_hashes[path.name]
    check(digest in (ROOT / "docs/PATCHER_VALIDATION.md").read_text(encoding="utf-8"),
          "Published kit SHA-256 absent from validation documentation")
    return {"kit_sha256": digest, "base_ips": bc, "final_ips": fc, "p1": p1, "p2": p2,
            "neo_sha256": meta["neo_sha256"], "neosd_c32_sha256": c32['neo_sha256'], "components": len(final)}


def run(cmd):
    print("+", *map(str, cmd), flush=True)
    subprocess.run(list(map(str, cmd)), cwd=ROOT, check=True)


def verify_jump_stock(stock):
    """The two supported WHP input variants share this pinned program ROM."""
    with ZipFile(stock) as archive:
        matches = [info for info in archive.infolist()
                   if info.file_size == 0x200000 and info.CRC == 0xafaa4702]
        check(len(matches) == 1, "Expected one stock WHP P1 for direction-table audit")
        p1 = archive.read(matches[0])
    check(hashlib.sha1(p1).hexdigest() == "83d122fddf17d4774353abf4a0655f3939f7b752",
          "Incorrect stock WHP P1 SHA-1 for direction-table audit")
    # The original P1 uses the two 1 MiB halves in reverse file order. The
    # 68000 view also swaps the bytes of each 16-bit word.
    verify_stock(word_swap(p1[0x100000:] + p1[:0x100000]))


def verify_jump_output(output):
    with ZipFile(output / "whpdm.zip") as archive:
        p1 = word_swap(archive.read("whpr-p1.p1"))
    check(p1[DECODER:DECODER + len(CORRECTED)] == CORRECTED,
          "Released direction decoder must not read the overwritten table")


def rebuild(stock, work, expected):
    pack = PATCHES / "WHPR_IPS.zip"
    output = work / "OUT"
    source_hash = sha(stock.read_bytes())
    jump_fix = expected["neo_sha256"] in (API["JUMP_DIRECTION_NEO_SHA256"], API["JUNGLE_FLOOR_NEO_SHA256"], API["JUNGLE_FLOOR_V2_NEO_SHA256"], API["RESIDUAL_ARENA_NEO_SHA256"], API["OIL_GUARD_NEO_SHA256"], API["COMBINED_NEO_SHA256"], API["GEOLITH_FIX_NEO_SHA256"], API["DM_PALETTE_NEO_SHA256"], API["QUOTE_MARGIN_NEO_SHA256"], API["CPU_RECOVERY_NEO_SHA256"])
    if jump_fix:
        verify_jump_stock(stock)
    API["patch_rom"](stock, pack, output, backbit=True, darksoft=True, neosd=True)
    check(sha(stock.read_bytes()) == source_hash, "Stock input changed")
    check(sha((output / "WHPR.neo").read_bytes()) == expected["neo_sha256"], "NEO fingerprint mismatch")
    check(sha((output / API['NEOSD_NAME']).read_bytes()) == expected['neosd_c32_sha256'], 'NeoSD C32 fingerprint mismatch')
    if jump_fix:
        verify_jump_output(output)
    run([sys.executable, ROOT / "tools/build/verify_exports.py", output])
    hashes = {p.name: sha(p.read_bytes()) for p in output.iterdir() if p.is_file()}
    try:
        API["patch_rom"](stock, pack, output, backbit=True, darksoft=True, neosd=True)
    except FileExistsError:
        pass
    except ValueError as exc:
        check("already contains" in str(exc), "Unexpected overwrite error: " + str(exc))
    else:
        raise ValueError("Existing output was not protected")
    check(hashes == {p.name: sha(p.read_bytes()) for p in output.iterdir() if p.is_file()},
          "Existing output changed")
    with ZipFile(pack) as src, ZipFile(work / "damaged.zip", "w", ZIP_DEFLATED) as dst:
        for n in src.namelist():
            data = src.read(n)
            dst.writestr(n, data + b"bad" if n == "final.zip" else data)
    try:
        API["patch_rom"](stock, work / "damaged.zip", work / "bad-out")
    except ValueError as exc:
        check("integrity" in str(exc), "Unexpected damaged kit error: " + str(exc))
    else:
        raise ValueError("Damaged kit accepted")
    check(not any((work / "bad-out").iterdir()), "Damaged kit produced output")
    return output, hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, help="Original WHP version A or B ZIP")
    parser.add_argument("--bios-dir", type=Path, help="Directory with user-owned BIOS archives")
    parser.add_argument("--mame", default="mame")
    parser.add_argument("--report", type=Path, default=Path("release-audit.json"))
    parser.add_argument("--evidence", type=Path, default=Path("release-audit-logs"),
                        help="Directory for MAME logs and traces; no ROM files")
    args = parser.parse_args()
    report = {"static": "NOT_RUN", "unit": "NOT_RUN", "rebuild": "NOT_RUN", "mame": "NOT_RUN",
              "hardware": "NOT_RUN"}
    try:
        report["commit"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        report["fingerprints"] = audit()
        report["static"] = "PASS"
        run([sys.executable, ROOT / "tools/build/test_backbit.py"])
        run([sys.executable, ROOT / "tools/build/test_stock_versions.py"])
        run([sys.executable, ROOT / "tools/build/test_kit_preflight.py"])
        run([sys.executable, ROOT / "tools/build/test_jump_direction_fix.py"])
        run([sys.executable, ROOT / "tools/build/test_jungle_hud_raster.py"])
        run([sys.executable, ROOT / "tools/build/test_jungle_be1_raster.py"])
        run([sys.executable, ROOT / "tools/build/test_residual_arena_raster.py"])
        run([sys.executable, ROOT / "tools/build/test_roster.py"])
        run([sys.executable, ROOT / "tools/build/test_audio_warm_reset.py"])
        run([sys.executable, ROOT / "tools/build/test_zeus_navigation.py"])
        run([sys.executable, ROOT / "tools/build/test_fighter_contract.py"])
        run([sys.executable, ROOT / "tools/build/test_roster_integration_audit.py"])
        run([sys.executable, ROOT / "tools/build/test_roster_allocation_audit.py"])
        run([sys.executable, ROOT / "tools/build/test_roster_capacity_gate.py"])
        run([sys.executable, ROOT / "tools/build/test_roster_state_compaction.py"])
        run([sys.executable, ROOT / "tools/build/test_roster_extension_package.py"])
        run([sys.executable, ROOT / "tools/build/test_roster_animation_package.py"])
        run([sys.executable, ROOT / "tools/build/test_roster_animation_codec.py"])
        run([sys.executable, ROOT / "tools/build/test_state_reader_model.py"])
        run([sys.executable, ROOT / "tools/build/test_state_reader_probe.py"])
        run([sys.executable, ROOT / "tools/build/test_m68k_llvm.py"])
        run([sys.executable, ROOT / "tools/build/test_collision_dispatch.py"])
        run([sys.executable, ROOT / "tools/build/test_fixed_tail_audit.py"])
        run([sys.executable, ROOT / "tools/build/test_attack_contract.py"])
        run([sys.executable, ROOT / "tools/build/test_fighter_sprite_contract.py"])
        run([sys.executable, ROOT / "tools/art/test_fighter_tiles.py"])
        run([sys.executable, ROOT / "tools/art/test_fighter_tile_flips.py"])
        run([sys.executable, ROOT / "tools/mame/test_jump_direction_results.py"])
        run([sys.executable, ROOT / "tools/mame/test_mode_results.py"])
        run([sys.executable, ROOT / "tools/mame/test_arena_matrix_results.py"])
        run([sys.executable, ROOT / "tools/mame/test_combat_results.py"])
        run([sys.executable, ROOT / "tools/mame/test_hardware_bench.py"])
        run([sys.executable, ROOT / "tools/mame/test_hardware_inputs.py"])
        run([sys.executable, ROOT / "tools/mame/test_hardware_assets.py"])
        run([sys.executable, ROOT / "tools/mame/test_roster_emulator_bench.py"])
        run([sys.executable, ROOT / "tools/mame/test_roster_capacity_bench.py"])
        run([sys.executable, ROOT / "tools/mame/test_roster_state_compaction_bench.py"])
        run([sys.executable, ROOT / "tools/mame/test_roster_flip_bench.py"])
        run([sys.executable, ROOT / "tools/mame/test_roster_extension_package_bench.py"])
        run([sys.executable, ROOT / "tools/mame/test_roster_animation_bench.py"])
        run([sys.executable, ROOT / "tools/mame/test_roster_animation_performance.py"])
        run([sys.executable, ROOT / "tools/mame/test_compare_combat_baseline.py"])
        run([sys.executable, ROOT / "tools/mame/test_cadence_phases.py"])
        report["unit"] = "PASS"
        if args.bios_dir and not args.stock:
            raise ValueError("--bios-dir requires --stock")
        if args.stock:
            with tempfile.TemporaryDirectory(prefix="whpr-audit-") as tmp:
                work = Path(tmp)
                output, report["outputs"] = rebuild(args.stock.resolve(), work, report["fingerprints"])
                report["rebuild"] = "PASS"
                if args.bios_dir:
                    rompath = str(output) + ";" + str(args.bios_dir.resolve())
                    run([args.mame, "-hashpath", output, "-rompath", rompath, "-verifysoftware", "neogeo"])
                    profiles = report["mame_profiles"] = {}
                    summaries = report["mame_scenarios"] = {}
                    for system, bios in (("aes", "unibios40"), ("neogeo", "euro")):
                        try:
                            run([sys.executable, ROOT / "tools/mame/test_modes.py", "--mame", args.mame,
                             "--system", system, "--bios", bios, "--compact-banks", "--all",
                             "--hashpath", output, "--rompath", rompath, "--output", work / system])
                        except subprocess.CalledProcessError:
                            profiles[system] = "FAIL"
                        else:
                            profiles[system] = "PASS"
                        finally:
                            summary = work / system / "scenario-results.json"
                            if summary.is_file():
                                summaries[system] = json.loads(summary.read_text(encoding="utf-8"))
                            for trace in (work / system).rglob("*"):
                                if trace.is_file() and trace.suffix in (".log", ".csv", ".tsv", ".json"):
                                    dest = args.evidence / system / trace.relative_to(work / system)
                                    dest.parent.mkdir(parents=True, exist_ok=True)
                                    dest.write_bytes(trace.read_bytes())
                    report["mame"] = "FAIL" if "FAIL" in profiles.values() else "PASS"
                    check(report["mame"] == "PASS", "MAME scenario failures; see the per-profile evidence")
    except Exception as exc:
        report["error"] = str(exc)
        raise
    finally:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

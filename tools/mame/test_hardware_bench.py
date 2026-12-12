#!/usr/bin/env python3
"""ROM-free regression tests for evidence integrity and negative controls."""

import copy
import argparse
import hashlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile
from zlib import crc32

import hardware_bench as bench
from hardware_fixture import build_fixture, CASES


def trace_rows():
    rows = [{"kind": "header", "schema": 2, "session": "fresh-session", "case": "baseline",
             "profile": "aes:unibios40", "system": "aes", "mame_version": "0.276",
             "arm_frame": 500, "frame": 0, "time": 0, "cpu_exceptions_enabled": True},
            {"kind": "arm", "frame": 500, "time": 500 / 60}]
    rows += [{"kind": "heartbeat", "frame": frame, "time": frame / 60} for frame in range(560, 900, 60)]
    rows += [{"kind": "footer", "session": "fresh-session", "frame": 900, "time": 15,
              "armed_frames": 400, "counts": {"bank_writes": 2, "vram_writes": 400,
                                              "vram_data_writes": 381, "watchdog_kicks": 900,
                                              "bank_window_samples": 400, "bank_window_resolved": 400,
                                              "bank_window_compared": 400, "bank_window_unknown": 0,
                                              "bank_window_mismatches": 0, "bank_window_paused_frames": 0,
                                              "fixed_window_samples": 400, "fixed_window_mismatches": 0},
              "bank_sampling": {"reference_ok": True},
              "event_counts": {}, "overflow": False, "observer_errors": 0, "details_suppressed": 0}]
    rows[-1]["cpu_exceptions"] = {
        "enabled": True, "healthy": True, "closed": True, "startup_closed": True, "observer_errors": 0,
        "backend": "mame-epset", "context_time": "lua_collection", "coverage_start_frame": 0,
        "coverage_start_time": 0, "arm_frame": 500, "last_poll_frame": 900, "last_poll_time": 15,
        "detail_limit": 16,
        **{key: dict.fromkeys(bench.EXCEPTION_CODES, 0) for key in (
            "native_counts", "startup_counts", "armed_counts", "detail_counts")},
    }
    rows[-1]["counts"].update(cpu_exceptions=0, cpu_exceptions_startup=0, cpu_exceptions_armed=0,
                             cpu_exception_details=0, cpu_exception_details_suppressed=0, cpu_exception_polls=902)
    return rows


def add_event(rows, code="BANK_BYTE", count=1, phase="armed"):
    frame = 420 if phase == "startup" else 520
    event = {"kind": "event", "frame": frame, "time": frame / 60, "code": code,
             "pc": 0x10e080, "sr": 0x2700, "address": 0x2ffff0, "mask": 0xff}
    rows.insert(1 if phase == "startup" else 2, event)
    rows[-1]["event_counts"][code] = count
    if code in {"BANK_WINDOW_MISMATCH", "FIXED_WINDOW_MISMATCH"}:
        rows[-1]["counts"]["bank_window_mismatches" if code.startswith("BANK_") else "fixed_window_mismatches"] = count
    if code in bench.EXCEPTION_CODES:
        event.update(source="native_exception_hook", vector=bench.EXCEPTION_CODES[code],
                     observation_phase=phase, native_occurrence=1, context_time="lua_collection")
        meta = rows[-1]["cpu_exceptions"]
        meta["native_counts"][code] = meta[phase + "_counts"][code] = count
        meta["detail_counts"][code] = 1
        counters = rows[-1]["counts"]
        counters["cpu_exceptions"] += count
        counters["cpu_exceptions_" + phase] += count
        counters["cpu_exception_details"] += 1
        counters["cpu_exception_details_suppressed"] += count - 1
    rows[-1]["details_suppressed"] += count - 1
    return rows


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "trace.jsonl"

    def write(self, rows):
        for index, row in enumerate(rows):
            row["seq"] = index
        self.path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    def validate(self, rows=None, **extra):
        if rows is not None:
            self.write(rows)
        return bench.validate_trace(self.path, session="fresh-session", case="baseline",
                                    profile="aes:unibios40", **extra)

    def test_complete_observation_passes(self):
        self.assertEqual(self.validate(trace_rows())["status"], "PASS")

    def test_vram_qualification_requires_all_word_and_sprite_list_samples(self):
        rows = trace_rows()
        rows[0]["sprite_rom_tiles"] = 0x80000
        samples = len(rows) - 2
        counts = rows[-1]["counts"]
        counts.update(vram_audit_samples=samples, vram_words_compared=samples * 0x8700,
                      vram_sprite_lists_checked=samples * 2, vram_dirty_words_compared=50, vram_tiles_checked=42)
        self.assertEqual(self.validate(rows, sprite_tiles=0x80000)["status"], "PASS")
        counts["vram_words_compared"] -= 1
        self.assertEqual(self.validate(rows, sprite_tiles=0x80000)["status"], "INCOMPLETE")

    def test_missing_trace_is_incomplete(self):
        self.assertEqual(self.validate()["status"], "INCOMPLETE")

    def test_missing_footer_is_incomplete(self):
        self.assertEqual(self.validate(trace_rows()[:-1])["status"], "INCOMPLETE")

    def test_truncated_last_line_is_incomplete(self):
        self.write(trace_rows())
        self.path.write_text(self.path.read_text().rstrip("\n"))
        self.assertEqual(self.validate()["status"], "INCOMPLETE")

    def test_foreign_session_cannot_reuse_old_pass(self):
        rows = trace_rows()
        rows[0]["session"] = rows[-1]["session"] = "yesterday"
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")

    def test_wrong_profile_case_or_system_rejected(self):
        for key, value in (("profile", "neogeo:euro"), ("case", "bank_byte"), ("system", "neogeo")):
            with self.subTest(key=key):
                rows = trace_rows()
                rows[0][key] = value
                self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")

    def test_sequence_gap_is_incomplete(self):
        self.write(trace_rows())
        self.path.write_text(self.path.read_text().replace('"seq": 2', '"seq": 3'))
        self.assertEqual(self.validate()["status"], "INCOMPLETE")

    def test_duplicate_footer_is_incomplete(self):
        rows = trace_rows()
        rows.append(copy.deepcopy(rows[-1]))
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")

    def test_duplicate_json_key_is_incomplete(self):
        self.write(add_event(trace_rows()))
        raw = self.path.read_text().replace('"event_counts": {"BANK_BYTE": 1}',
                                            '"event_counts": {"BANK_BYTE": 1}, "event_counts": {}')
        self.path.write_text(raw)
        self.assertEqual(self.validate()["status"], "INCOMPLETE")

    def test_invalid_json_types_never_raise_or_pass(self):
        for key, value in (("kind", []), ("time", 10 ** 400), ("schema", True), ("frame", True)):
            with self.subTest(key=key):
                rows = trace_rows()
                rows[0][key] = value
                self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")
        rows = add_event(trace_rows())
        rows[2]["code"] = []
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")

    def test_nonfinite_json_never_passes(self):
        rows = trace_rows()
        rows[2]["time"] = float("nan")
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")

    def test_frozen_or_reversed_clock_is_incomplete(self):
        rows = trace_rows()
        for row in rows:
            row["time"] = 0
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")
        rows = trace_rows()
        rows[3]["time"] = 0
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")

    def test_missing_arm_and_heartbeat_gaps_are_incomplete(self):
        rows = trace_rows()
        del rows[1]
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")
        rows = trace_rows()
        del rows[3]
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")

    def test_no_activity_is_not_observed(self):
        rows = trace_rows()
        rows[-1]["counts"]["bank_writes"] = 0
        self.assertEqual(self.validate(rows)["status"], "NOT_OBSERVED")

    def test_missing_activity_counter_is_incomplete(self):
        rows = trace_rows()
        del rows[-1]["counts"]["watchdog_kicks"]
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")

    def test_short_run_is_not_observed(self):
        rows = trace_rows()
        rows = rows[:2] + [dict(rows[-1], frame=540, time=9, armed_frames=40)]
        rows[-1]["cpu_exceptions"].update(last_poll_frame=540, last_poll_time=9)
        for key in ("bank_window_samples", "bank_window_resolved", "bank_window_compared", "fixed_window_samples"):
            rows[-1]["counts"][key] = 40
        self.assertEqual(self.validate(rows)["status"], "NOT_OBSERVED")

    def test_claimed_frames_cannot_exceed_actual_span(self):
        rows = trace_rows()
        rows[-1]["armed_frames"] = 900
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")

    def test_bank_samples_cannot_silently_disappear_or_pause(self):
        rows = trace_rows()
        rows[-1]["counts"]["bank_window_samples"] -= 1
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")
        rows = trace_rows()
        for key in ("bank_window_samples", "bank_window_resolved", "bank_window_compared", "fixed_window_samples"):
            rows[-1]["counts"][key] -= 20
        rows[-1]["counts"]["bank_window_paused_frames"] = 20
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")
        self.assertEqual(self.validate(add_event(rows, "UNEXPECTED_RESET"))["status"], "FAIL")

    def test_persistent_bank_corruption_is_not_bounded_by_bank_writes(self):
        rows = add_event(trace_rows(), "BANK_WINDOW_MISMATCH", count=300)
        result = self.validate(rows)
        self.assertEqual(result["status"], "FAIL", result)
        self.assertEqual(result["event_counts"]["BANK_WINDOW_MISMATCH"], 300)

    def test_unknown_window_cannot_be_hidden_by_erasing_its_event(self):
        rows = trace_rows()
        rows[-1]["counts"].update(bank_window_unknown=1, bank_window_resolved=399, bank_window_compared=399)
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")

    def test_native_exception_before_arm_is_preserved_and_fails(self):
        result = self.validate(add_event(trace_rows(), "CPU_ILLEGAL_INSTRUCTION", phase="startup"))
        self.assertEqual(result["status"], "FAIL", result)
        self.assertEqual(result["counts"]["cpu_exceptions_startup"], 1)
        self.assertEqual(result["counts"]["cpu_exceptions_armed"], 0)
        result = self.validate(add_event(trace_rows(), "BANK_BYTE", phase="startup"))
        self.assertEqual(result["status"], "INCOMPLETE")

    def test_disabled_native_monitor_cannot_qualify_the_bench(self):
        rows = trace_rows()
        rows[-1]["cpu_exceptions"] = {"enabled": False}
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")

    def test_native_counter_cannot_hide_a_lost_exception_detail(self):
        rows = trace_rows()
        rows[-1]["cpu_exceptions"]["native_counts"]["CPU_ADDRESS_ERROR"] = 1
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")
        rows = add_event(trace_rows(), "CPU_ADDRESS_ERROR")
        rows[2]["observation_phase"] = []
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")

    def test_rom_corruption_control_requires_explicit_injection_witness(self):
        result = self.validate(add_event(trace_rows(), "BANK_WINDOW_MISMATCH"))
        spec = dict(CASES["bank_window"], name="bank_window")
        cpu = "HW_FIXTURE_RESULT case=bank_window synthetic=1 cpu_executed=1 loops_seen=30 resets_requested=0 PASS"
        marker = "HW_FIXTURE_INJECTION case=bank_window origin=emulator_fault_injection address=201010 restored=1 PASS"
        self.assertEqual(bench.check_control(result, spec, cpu)["status"], "FAIL")
        self.assertEqual(bench.check_control(result, spec, cpu + "\n" + marker)["status"], "PASS")
        self.assertEqual(bench.check_control(result, spec, cpu + "\n" + marker + "\n" + marker)["status"], "FAIL")

    def test_hardware_faults_fail_even_without_visible_crash(self):
        for code in sorted(bench.ERROR_CODES):
            with self.subTest(code=code):
                result = self.validate(add_event(trace_rows(), code))
                self.assertEqual(result["status"], "FAIL")
                self.assertIn(code, result["violations"])

    def test_indicators_require_review_not_hardware_failure(self):
        for code in sorted(bench.REVIEW_CODES):
            with self.subTest(code=code):
                result = self.validate(add_event(trace_rows(), code))
                self.assertEqual(result["status"], "REVIEW")
                self.assertFalse(result["violations"])

    def test_tap_failure_and_overflow_never_pass(self):
        for code in bench.INCOMPLETE_CODES:
            with self.subTest(code=code):
                self.assertEqual(self.validate(add_event(trace_rows(), code))["status"], "INCOMPLETE")
        rows = trace_rows()
        rows[-1]["overflow"] = True
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")

    def test_suppressed_details_keep_total_fault_count(self):
        rows = add_event(trace_rows(), count=100)
        rows[-1]["counts"]["bank_writes"] = 100
        result = self.validate(rows)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["event_counts"]["BANK_BYTE"], 100)
        rows[-1]["details_suppressed"] = 0
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")

    def test_counter_cannot_hide_reported_fault(self):
        rows = add_event(trace_rows())
        rows[-1]["event_counts"] = {}
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")
        rows = add_event(trace_rows())
        rows[-1]["counts"]["bank_writes"] = 0
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")

    def test_unexplained_counter_and_unknown_code_are_incomplete(self):
        rows = trace_rows()
        rows[-1]["event_counts"] = {"BANK_BYTE": 1}
        rows[-1]["details_suppressed"] = 1
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")
        rows = add_event(trace_rows(), "UNKNOWN_FUTURE_CODE")
        self.assertEqual(self.validate(rows)["status"], "INCOMPLETE")

    def test_subprocess_failure_and_lua_error_override_clean_trace(self):
        for args in ({"returncode": 1}, {"returncode": None}, {"runtime_error": "[LUA ERROR]"}):
            with self.subTest(args=args):
                self.assertEqual(self.validate(trace_rows(), **args)["status"], "INCOMPLETE")
        self.assertIsNotNone(bench.RUNTIME_ERROR.search("HARDWARE_OBSERVER_ERROR trace I/O: disk full"))

    def test_continue_must_be_observed(self):
        rows = trace_rows()
        rows[-1]["counts"].update(dm_frames=240, continue_frames=0, mode_entries=1)
        required = dict(bench.BASE_COVERAGE, dm_frames=240, continue_frames=1, mode_entries=2)
        self.assertEqual(self.validate(rows, required=required)["status"], "NOT_OBSERVED")

    def test_expected_fault_needs_cpu_witness(self):
        result = self.validate(add_event(trace_rows()))
        spec = {"name": "bank_byte", "expected_codes": ["BANK_BYTE"]}
        witness = "HW_FIXTURE_RESULT case=bank_byte synthetic=1 cpu_executed=1 loops_seen=30 resets_requested=0 PASS"
        self.assertEqual(bench.check_control(result, spec, witness)["status"], "PASS")
        for log in ("", witness + "\n" + witness, witness.replace("loops_seen=30", "loops_seen=0")):
            self.assertEqual(bench.check_control(result, spec, log)["status"], "FAIL")

    def test_control_rejects_wrong_fault_and_incomplete_evidence(self):
        result = self.validate(add_event(trace_rows()))
        spec = {"name": "port_alias", "expected_codes": ["BANK_PORT_ALIAS"]}
        witness = "HW_FIXTURE_RESULT case=port_alias synthetic=1 cpu_executed=1 loops_seen=30 resets_requested=0 PASS"
        self.assertEqual(bench.check_control(result, spec, witness)["status"], "FAIL")
        result = self.validate(add_event(trace_rows()), returncode=None)
        self.assertEqual(bench.check_control(result, {"name": "bank_byte", "expected_codes": ["BANK_BYTE"]},
                                            witness.replace("port_alias", "bank_byte"))["status"], "FAIL")

    def test_mvs_reset_control_requires_explicit_post_reset_mapping_loss(self):
        rows = add_event(trace_rows(), "UNEXPECTED_RESET")
        rows.insert(3, {"kind": "event", "frame": 521, "time": 521 / 60, "code": "TAP_GAP",
                        "reason": "write_mapping_changed", "mode": "rw", "pc": 0xc00000, "sr": 0x2700})
        rows[-1]["event_counts"]["TAP_GAP"] = 1
        spec = {"name": "reset", "expected_codes": ["UNEXPECTED_RESET"], "expected_reset_mapping_gap": True}
        witness = "HW_FIXTURE_RESULT case=reset synthetic=1 cpu_executed=1 loops_seen=30 resets_requested=1 PASS"
        result = self.validate(rows)
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertEqual(bench.check_control(result, spec, witness)["status"], "PASS")
        # The same incomplete trace never passes an ordinary control/game.
        self.assertEqual(bench.check_control(result, dict(spec, expected_reset_mapping_gap=False), witness)["status"], "FAIL")
        for mutation in ("wrong_reason", "before_reset", "suppressed_gap", "extra_error", "no_reset"):
            with self.subTest(mutation=mutation):
                damaged = copy.deepcopy(result)
                if mutation == "wrong_reason":
                    damaged["events"][1]["reason"] = "missing_frame_callback"
                elif mutation == "before_reset":
                    damaged["events"][1]["time"] = 0
                elif mutation == "suppressed_gap":
                    damaged["event_counts"]["TAP_GAP"] = 2
                elif mutation == "extra_error":
                    damaged["integrity_errors"].append("trace overflow")
                else:
                    damaged["events"] = damaged["events"][1:]
                self.assertEqual(bench.check_control(damaged, spec, witness)["status"], "FAIL")

    def test_reset_control_requires_every_read_and_write_mapping_detail(self):
        rows = add_event(trace_rows(), "UNEXPECTED_RESET")
        for i in range(25):
            rows.insert(3+i, {"kind": "event", "frame": 521, "time": 521 / 60 + i / 1000000,
                            "code": "TAP_GAP", "reason": "read_mapping_changed" if i % 2 else "write_mapping_changed",
                            "mode": "r" if i % 2 else "rw", "pc": 0xc00000, "sr": 0x2700})
        rows[-1]["event_counts"]["TAP_GAP"] = 25
        result = self.validate(rows)
        spec = {"name": "reset", "expected_codes": ["UNEXPECTED_RESET"], "expected_reset_mapping_gap": True}
        witness = "HW_FIXTURE_RESULT case=reset synthetic=1 cpu_executed=1 loops_seen=30 resets_requested=1 PASS"
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertEqual(bench.check_control(result, spec, witness)["status"], "PASS")
        # A labelled read with a write-only mode is not evidence of this expected interruption.
        result["events"][2]["mode"] = "w"
        self.assertEqual(bench.check_control(result, spec, witness)["status"], "FAIL")

    def test_only_bios_palette_writes_after_a_declared_reset_are_expected(self):
        rows = add_event(trace_rows(), "UNEXPECTED_RESET")
        rows.insert(3, {"kind": "event", "frame": 521, "time": 521 / 60, "code": "TAP_GAP",
                        "reason": "write_mapping_changed", "mode": "rw", "pc": 0xc00000, "sr": 0x2700})
        rows.insert(4, {"kind": "event", "frame": 522, "time": 522 / 60, "code": "PALETTE_ACTIVE_ACCESS",
                        "pc": 0xc13146, "sr": 0x2700})
        rows[-1]["event_counts"].update(TAP_GAP=1, PALETTE_ACTIVE_ACCESS=100)
        rows[-1]["counts"]["palette_bios_reset_writes"] = 100
        rows[-1]["details_suppressed"] = 99
        spec = {"name": "reset", "expected_codes": ["UNEXPECTED_RESET"], "expected_reset_mapping_gap": True}
        witness = "HW_FIXTURE_RESULT case=reset synthetic=1 cpu_executed=1 loops_seen=30 resets_requested=1 PASS"
        result = self.validate(rows)
        self.assertIn("PALETTE_ACTIVE_ACCESS", result["review"])
        self.assertEqual(bench.check_control(result, spec, witness)["status"], "PASS")
        result["counts"]["palette_bios_reset_writes"] -= 1
        self.assertEqual(bench.check_control(result, spec, witness)["status"], "FAIL")

        rows.pop(3)
        rows[-1]["event_counts"].pop("TAP_GAP")
        aes = self.validate(rows)
        self.assertEqual(aes["status"], "FAIL")
        self.assertEqual(bench.check_control(aes, dict(spec, expected_reset_mapping_gap=False), witness)["status"], "PASS")
        self.assertEqual(bench.check_control(aes, dict(spec, expected_codes=[], expected_reset_mapping_gap=False),
                                            witness)["status"], "FAIL")

    def test_previous_failure_cannot_be_erased_by_later_incomplete(self):
        self.assertEqual(bench.aggregate(["PASS", "FAIL", "INCOMPLETE"]), "FAIL")
        self.assertEqual(bench.aggregate([]), "NOT_OBSERVED")

    def test_reused_evidence_directory_is_rejected(self):
        with mock.patch("hardware_bench.run_bench") as run, mock.patch("sys.stderr", new_callable=io.StringIO):
            with self.assertRaises(SystemExit) as exc:
                bench.main(["selftest", "--output", self.temp.name, "--bios-dir", self.temp.name])
        self.assertEqual(exc.exception.code, 2)
        run.assert_not_called()


class SyntheticFixtureTests(unittest.TestCase):
    def test_fixture_is_deterministic_original_and_standard_slot(self):
        with tempfile.TemporaryDirectory() as temp:
            first = build_fixture(Path(temp) / "a")
            second = build_fixture(Path(temp) / "b")
            self.assertEqual(first["sha256"], second["sha256"])
            tree = ET.parse(Path(first["hashpath"]) / "neogeo.xml")
            self.assertIsNotNone(tree.find("./software/part/feature[@name='slot'][@value='rom']"))
            with ZipFile(first["zip"]) as archive:
                self.assertEqual(set(archive.namelist()), set(first["files"]))
                data = archive.read("diag-p.bin")
                self.assertEqual(len(data), 0x800000)
                unswapped = bytearray(len(data))
                unswapped[::2], unswapped[1::2] = data[1::2], data[::2]
                self.assertEqual(unswapped[0x180:0x189], b"SYNTHETIC")
            self.assertTrue(first["synthetic"])

    def test_all_controls_have_known_distinct_fault_contracts(self):
        self.assertEqual(CASES["baseline"]["expected_codes"], [])
        covered = set()
        for case, spec in CASES.items():
            expected = set(spec["expected_codes"])
            self.assertTrue(expected <= bench.ERROR_CODES)
            if case not in {"baseline", "vector_reads", "trap15", "video_integrity"}:
                self.assertTrue(expected or spec.get("expected_review_codes"))
            covered.update(expected)
        self.assertEqual(covered, bench.ERROR_CODES - {"CPU_BUS_ERROR"})


class GameMediaTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        directory = Path(temp.name)
        self.staged = {"zip": directory / "whpdm.zip", "hashpath": directory,
                       "program": directory / "program.bin"}
        self.chips = {name: bytes([index]) * size for index, (name, size) in enumerate(bench.GAME_PROGRAM_CHIPS)}
        self.chips["whpr-c1.c1"] = b"synthetic sprite"
        self.staged["program"].write_bytes(b"".join(self.chips[name] for name, _ in bench.GAME_PROGRAM_CHIPS))
        root = ET.Element("softwarelist", name="neogeo")
        part = ET.SubElement(ET.SubElement(root, "software", name="whpdm"), "part", interface="neo_cart")
        ET.SubElement(part, "feature", name="slot", value="rom")
        program = ET.SubElement(part, "dataarea", name="maincpu", size="0x800000")
        sprites = ET.SubElement(part, "dataarea", name="sprites", size="0x80")
        self.nodes = []
        for name, data in self.chips.items():
            is_program = name != "whpr-c1.c1"
            area = program if is_program else sprites
            node = ET.SubElement(area, "rom", name=name, size=hex(len(data)), crc=f"{crc32(data):08x}",
                                 sha1=hashlib.sha1(data).hexdigest())
            if is_program:
                node.attrib.update(offset="0x200000" if name.endswith(".p2") else "0x0", loadflag="load16_word_swap")
            self.nodes.append(node)
        self.tree = ET.ElementTree(root)
        self.write_inputs()

    def write_inputs(self):
        self.tree.write(self.staged["hashpath"] / "neogeo.xml")
        with ZipFile(self.staged["zip"], "w", compression=ZIP_DEFLATED) as archive:
            for name, data in self.chips.items():
                archive.writestr(name, data)

    def test_matching_archive_and_xml(self):
        self.assertEqual(bench.verify_game_media(self.staged), (3, 1))

    def test_same_size_sprite_with_stale_xml_digest_is_refused(self):
        chip = "whpr-c1.c1"
        self.chips[chip] = b"Synthetic sprite"
        # A matching CRC alone must not qualify a stale SHA-1.
        self.nodes[-1].set("crc", f"{crc32(self.chips[chip]):08x}")
        self.write_inputs()
        with self.assertRaisesRegex(ValueError, "CRC32/SHA-1: whpr-c1.c1"):
            bench.verify_game_media(self.staged)

    def test_wrong_program_reference_or_swapped_load_offset_is_refused(self):
        with self.staged["program"].open("r+b") as program:
            program.write(b"\xff")
        with self.assertRaisesRegex(ValueError, "program reference differs"):
            bench.verify_game_media(self.staged)
        self.nodes[1].set("offset", "0x0")
        self.write_inputs()
        with self.assertRaisesRegex(ValueError, "program layout.*whpr-p2.p2"):
            bench.verify_game_media(self.staged)


class ContinueCaptureTests(unittest.TestCase):
    def test_each_checkpoint_requires_one_completion_marker_and_two_files(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            tags = bench.CONTINUE_CAPTURES
            lines = [f"CONTINUE_EVENT case=continue_solo event=capture_{tag} frame=780 phase=0" for tag in tags]
            for tag in tags:
                (directory / (tag + ".png")).write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\x00IEND\xaeB`\x82")
                (directory / (tag + ".txt")).write_bytes(b"frame=780 phase=0\nEND WHPR CAPTURE\n")
            self.assertEqual(bench.missing_continue_captures(directory, "\n".join(lines), "continue_solo"), [])
            stale = "\n".join(lines).replace("frame=780", "frame=781", 1)
            self.assertEqual(bench.missing_continue_captures(directory, stale, "continue_solo"), [tags[0]])
            (directory / (tags[1] + ".txt")).write_bytes(b"frame=780 phase=0\n")
            (directory / (tags[-1] + ".png")).unlink()
            self.assertEqual(bench.missing_continue_captures(directory, "\n".join(lines + lines[:1]), "continue_solo"),
                             [tags[0], tags[1], tags[-1]])


class OrchestrationTests(unittest.TestCase):
    def test_existing_scenario_receives_clean_environment_and_process_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            output, execution = Path(temp), {}

            def execute(cmd, **kwargs):
                self.assertEqual(kwargs["env"]["WHPR_MODE_CASE"], "normal")
                self.assertNotIn("WHPR_STAGE_BANK", kwargs["env"])
                self.assertNotIn("TILES", kwargs["env"])
                self.assertNotIn("WHPR_BANK_IMAGE", kwargs["env"])
                self.assertEqual(kwargs["env"]["WHPR_HW_SESSION"], "new")
                self.assertIn("-log", cmd)
                (Path(kwargs["cwd"]) / "error.log").write_text("watchdog_fired: reset issued\n")
                kwargs["stdout"].write(b"WHPR_RESULT normal PASS\n")
                return SimpleNamespace(returncode=0)

            with mock.patch.dict("os.environ", {"WHPR_STAGE_BANK": "7", "TILES": "stale",
                                                "WHPR_BANK_IMAGE": "stale.bin"}), mock.patch(
                                                    "test_modes.subprocess.run", side_effect=execute):
                error = bench.test_modes.run_scenario(
                    "normal", "mame", "roms", output, 10, system="neogeo", bios="euro",
                    extra_env={"WHPR_HW_TRACE": str(output / "trace.jsonl"), "WHPR_HW_SESSION": "new"},
                    execution=execution)
            self.assertIsNone(error)
            self.assertEqual(execution["returncode"], 0)
            self.assertTrue((output / "normal-mame-error.log").is_file())

    def test_game_cannot_run_with_nonfunctioning_negative_controls(self):
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp)
            executable = dest / "mame"
            executable.write_bytes(b"mock executable, never executed")
            report = {"schema": 1, "scope": "unit test", "status": "INCOMPLETE", "runs": []}
            args = argparse.Namespace(mode="run", mame=str(executable), case=["normal"], all=False,
                                      profile=["aes:unibios40"], repeat=1, timeout=1)

            def sensor_run(cmd, out, env, timeout):
                # Deliberately broken sensor: every fault looks like baseline.
                rows = trace_rows()
                rows[0].update(session=env["WHPR_HW_SESSION"], case=env["WHPR_HW_CASE"],
                               profile=env["WHPR_HW_PROFILE"])
                rows[-1]["session"] = env["WHPR_HW_SESSION"]
                for index, row in enumerate(rows):
                    row["seq"] = index
                Path(env["WHPR_HW_TRACE"]).write_text("".join(json.dumps(row) + "\n" for row in rows))
                witness = ("HW_FIXTURE_RESULT case=%s synthetic=1 cpu_executed=1 loops_seen=30 "
                           "resets_requested=%d PASS" % (env["WHPR_HW_CASE"], env["WHPR_HW_CASE"] == "reset"))
                return 0, None, witness

            for filename in ("unused.bin", "neogeo.xml"):
                (dest / filename).write_bytes(b"mock input")
            for filename in ("whpdm.zip", "aes.zip"):
                with ZipFile(dest / filename, "w") as archive:
                    archive.writestr("mock-input", b"mock input")
            game = {"rompath": str(dest), "hashpath": str(dest), "program": str(dest / "unused.bin"),
                    "zip": str(dest / "whpdm.zip")}
            with mock.patch("hardware_bench.shutil.which", return_value=str(executable)), mock.patch(
                    "hardware_bench.subprocess.check_output", return_value="0.276"), mock.patch(
                    "hardware_bench.prepare_game", return_value=game), mock.patch(
                    "hardware_bench.verify_game_media", return_value=(24, 0x80000)), mock.patch(
                    "hardware_bench.execute", side_effect=sensor_run), mock.patch(
                    "test_modes.run_scenario") as play, mock.patch("sys.stdout", new_callable=io.StringIO):
                with self.assertRaisesRegex(ValueError, "sensor controls failed"):
                    bench.run_bench(args, dest, report)
            play.assert_not_called()
            self.assertEqual(report["sensor_controls"]["status"], "FAIL")

    def test_input_changed_during_run_invalidates_an_otherwise_clean_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp)
            executable, bios = dest / "mame", dest / "aes.zip"
            executable.write_bytes(b"mock executable")
            with ZipFile(bios, "w") as archive:
                archive.writestr("mock-input", b"mock input")
            report = {"schema": 1, "scope": "unit test", "status": "INCOMPLETE", "runs": []}
            args = argparse.Namespace(mode="selftest", mame=str(executable), bios_dir=dest,
                                      case=["baseline"], profile=["aes:unibios40"], repeat=2, timeout=1)

            def mutate_input(cmd, out, env, timeout):
                rows = trace_rows()
                rows[0]["session"] = rows[-1]["session"] = env["WHPR_HW_SESSION"]
                for index, row in enumerate(rows):
                    row["seq"] = index
                Path(env["WHPR_HW_TRACE"]).write_text("".join(json.dumps(row) + "\n" for row in rows))
                changed = bytearray(bios.read_bytes())
                changed[-1] ^= 1  # Same length; no metadata-only cache can be trusted.
                bios.write_bytes(changed)
                return 0, None, "HW_FIXTURE_RESULT case=baseline synthetic=1 cpu_executed=1 loops_seen=30 resets_requested=0 PASS"

            with mock.patch("hardware_bench.shutil.which", return_value=str(executable)), mock.patch(
                    "hardware_bench.subprocess.check_output", return_value="0.276"), mock.patch(
                    "hardware_bench.execute", side_effect=mutate_input) as run, mock.patch(
                    "sys.stdout", new_callable=io.StringIO):
                with self.assertRaisesRegex(ValueError, "input identity changed"):
                    bench.run_bench(args, dest, report)
            self.assertEqual(run.call_count, 1, "Later repetitions must not execute changed inputs")
            row = report["runs"][0]
            self.assertEqual(row["status"], "FAIL")
            self.assertEqual(row["observation"]["status"], "INCOMPLETE")
            self.assertEqual(len(row["input_changes_after"]), 1)
            self.assertIn("sha256", row["input_changes_after"][0]["fields"])

    def test_unexpected_error_is_recorded_without_erasing_previous_failure(self):
        def partial_run(args, dest, report):
            report["runs"].append({"profile": "aes:unibios40", "case": "baseline",
                                   "status": "FAIL", "evidence": "first-run"})
            raise TypeError("simulated late failure")

        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "new"
            with mock.patch("hardware_bench.run_bench", side_effect=partial_run), mock.patch(
                    "sys.stderr", new_callable=io.StringIO):
                code = bench.main(["selftest", "--output", str(dest), "--bios-dir", temp])
            report = json.loads((dest / "report.json").read_text())
            self.assertEqual(code, 1)
            self.assertEqual(report["status"], "FAIL")
            self.assertIn("TypeError", report["error"])


if __name__ == "__main__":
    unittest.main()

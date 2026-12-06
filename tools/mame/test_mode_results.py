#!/usr/bin/env python3
"""ROM-free regressions for accepting or rejecting MAME probe results."""

from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_modes import run_scenario, scenario_result


def report(*, decor="PASS", floor="PASS", probe="PASS", reset=0,
           samples=32000, max_px=8, bad_frames=0, outside=0, measured=1021):
    return [
        f"WHPR_RESULT decor_17 {decor}",
        f"RASTER_RESULT {probe} stage=17 reset={reset}",
        f"RASTER_FLOOR_RESULT {floor} stage=17 samples={samples} max_px={max_px} "
        f"bad_frames_gt8={bad_frames} outside_table_writes={outside} measured_frames={measured}",
    ]


class ModeResultsTest(unittest.TestCase):
    def test_complete_background_report(self):
        self.assertIsNone(scenario_result("decor_17", report()))
        self.assertIsNone(scenario_result("decor_17", report(samples=900, measured=900)))

    def test_single_sample_cannot_qualify_the_floor(self):
        for samples, measured in ((0, 0), (1, 1), (901, 1), (32000, 899)):
            with self.subTest(samples=samples, measured=measured):
                self.assertIsNotNone(scenario_result("decor_17", report(samples=samples, measured=measured)))

    def test_floor_pass_requires_complete_metrics(self):
        lines = report()
        for incomplete in ("RASTER_FLOOR_RESULT PASS stage=17 ",
                           lines[2].rsplit(" measured_frames=", 1)[0],
                           lines[2].replace("max_px=8", "max_px=nan"),
                           lines[2] + " extra=0"):
            with self.subTest(incomplete=incomplete):
                self.assertIsNotNone(scenario_result("decor_17", lines[:2] + [incomplete]))

    def test_probe_verdict_is_required(self):
        lines = report()
        self.assertIsNotNone(scenario_result("decor_17", [lines[0], lines[2]]))
        self.assertIsNotNone(scenario_result("decor_17", report(probe="FAIL")))
        self.assertIsNotNone(scenario_result("decor_17", report(reset=1)))
        self.assertIsNotNone(scenario_result("decor_17", report(probe="FAIL", reset=1)))

    def test_floor_pass_cannot_hide_reported_failures(self):
        for fields in ({"max_px": 80, "bad_frames": 1}, {"outside": 1},
                       {"max_px": 80}, {"bad_frames": 1},
                       {"samples": 0, "max_px": 80, "bad_frames": 1, "outside": 1}):
            with self.subTest(fields=fields):
                self.assertIsNotNone(scenario_result("decor_17", report(**fields)))

    def test_impossible_counters_are_rejected(self):
        for fields in ({"measured": 1022}, {"samples": 899, "measured": 900},
                       {"max_px": 257, "bad_frames": 1}, {"bad_frames": 1022, "max_px": 20}):
            with self.subTest(fields=fields):
                self.assertIsNotNone(scenario_result("decor_17", report(**fields)))

    def test_wrong_stage_or_scenario_is_rejected(self):
        lines = report()
        for index in range(3):
            wrong = lines.copy()
            wrong[index] = wrong[index].replace("17", "18")
            self.assertIsNotNone(scenario_result("decor_17", wrong))

    def test_duplicate_markers_are_rejected(self):
        lines = report()
        for line in lines:
            self.assertIsNotNone(scenario_result("decor_17", lines + [line]))

    def test_lua_errors_override_pass(self):
        for error in ("[LUA ERROR] callback failed", "  [LUA ERROR] callback failed"):
            self.assertEqual(scenario_result("decor_17", report() + [error]), "erreur d’exécution Lua")

    def test_failure_diagnostics_distinguish_the_probes(self):
        self.assertEqual(scenario_result("decor_17", report(floor="FAIL", outside=1)),
                         "échec des assertions raster")
        self.assertEqual(scenario_result("decor_17", report(decor="FAIL", floor="FAIL", outside=1)),
                         "échec des assertions décor et raster")
        self.assertEqual(scenario_result("decor_17", report(decor="FAIL")), "échec des assertions Lua")

    def test_other_scenarios_keep_their_verdict_contract(self):
        self.assertIsNone(scenario_result("normal", ["WHPR_RESULT normal PASS"]))
        self.assertIsNotNone(scenario_result("normal", ["WHPR_RESULT normal FAIL"]))
        self.assertIsNotNone(scenario_result("normal", []))
        self.assertIsNotNone(scenario_result("normal", ["WHPR_RESULT normal PASS"] * 2))

    def test_runner_uses_the_combined_verdict(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            for lines, succeeds in ((report(), True),
                                    (report(samples=901, measured=1), False),
                                    ([report()[0], "RASTER_FLOOR_RESULT PASS stage=17 "], False)):
                def emulate(command, **kwargs):
                    self.assertTrue(kwargs["env"]["DRIVE_SCRIPT"].endswith("raster_detail.lua"))
                    kwargs["stdout"].write(("\n".join(lines) + "\n").encode("utf-8"))
                    return subprocess.CompletedProcess(command, 0)
                with patch("test_modes.subprocess.run", side_effect=emulate):
                    result = run_scenario("decor_17", "unused-mame", tmp, output, 1, 0x2f9000)
                self.assertEqual(result is None, succeeds)


if __name__ == "__main__":
    unittest.main()

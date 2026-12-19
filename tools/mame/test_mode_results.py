#!/usr/bin/env python3
"""ROM-free regressions for accepting or rejecting MAME probe results."""

from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_modes import run_scenario, scenario_result


def report(*, decor="PASS", floor="PASS", probe="PASS", reset=0,
           samples=32000, max_px=8, bad_frames=0, outside=0, measured=1021,
           speed="standard", active=1021, speed_frames=1021, foreground=0,
           traps=0, offscreen=0, pool=99, raster_lines=32000, cage=0):
    return [
        f"WHPR_RESULT decor_17 {decor}",
        f"RASTER_RESULT {probe} stage=17 reset={reset}",
        f"RASTER_FLOOR_RESULT {floor} stage=17 samples={samples} max_px={max_px} "
        f"bad_frames_gt8={bad_frames} outside_table_writes={outside} measured_frames={measured}",
        f"WHPR_DECOR_METRICS stage=17 speed={speed} active={active} speed_frames={speed_frames} "
        f"foreground={foreground} traps={traps} offscreen={offscreen} pool={pool} "
        f"raster_lines={raster_lines} cage={cage}",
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
                self.assertIsNotNone(scenario_result("decor_17", lines[:2] + [incomplete] + lines[3:]))

    def test_probe_verdict_is_required(self):
        lines = report()
        self.assertIsNotNone(scenario_result("decor_17", [lines[0], lines[2], lines[3]]))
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
        for index in range(len(lines)):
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

    def test_decor_pass_requires_matching_speed_and_coverage(self):
        self.assertIsNone(scenario_result("decor_17", report(speed="turbo"), background_speed="turbo"))
        self.assertIsNotNone(scenario_result("decor_17", report(), background_speed="turbo"))
        for fields in ({"speed_frames": 1020}, {"speed_frames": 1022},
                       {"active": 899, "speed_frames": 899}, {"active": 1022, "speed_frames": 1022}):
            with self.subTest(fields=fields):
                self.assertIsNotNone(scenario_result("decor_17", report(**fields)))
        self.assertIsNotNone(scenario_result("decor_17", report()[:-1]))

    def test_foreground_trap_and_pool_failures_cannot_hide_behind_pass(self):
        for fields in ({"foreground": 1}, {"traps": 1}, {"pool": 101}, {"raster_lines": 0}):
            with self.subTest(fields=fields):
                self.assertIsNotNone(scenario_result("decor_17", report(**fields)))
        self.assertIsNone(scenario_result("decor_17", report(offscreen=1)))
        cage = [line.replace("17", "1c") for line in report(cage=960)]
        self.assertIsNotNone(scenario_result("decor_1c", cage))
        cage[-1] = cage[-1].replace("cage=960", "cage=961")
        self.assertIsNone(scenario_result("decor_1c", cage))

    def test_packed_palette_check_is_required_when_selected(self):
        clean = "RASTER_PALETTE reserved_attr_writes=0"
        for markers in ([], [clean, clean], ["RASTER_PALETTE reserved_attr_writes=1"]):
            with self.subTest(markers=markers):
                self.assertIsNotNone(scenario_result("decor_17", report() + markers, packed_palettes=True))
        self.assertIsNone(scenario_result("decor_17", report() + [clean], packed_palettes=True))

    def test_alternate_start_preserves_explicit_palette_check_and_sanitizes_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            def emulate(command, **kwargs):
                env = kwargs["env"]
                self.assertEqual(env["T"], "2360")
                self.assertEqual(env["WHPR_DECOR_SPEED"], "turbo")
                self.assertEqual(env["WHPR_PACKED_PALETTES"], "1")
                self.assertNotIn("WHPR_NATIVE_TURBO", env)
                self.assertNotIn("TILES", env)
                lines = report(speed="turbo") + ["RASTER_PALETTE reserved_attr_writes=0"]
                kwargs["stdout"].write(("\n".join(lines) + "\n").encode("utf-8"))
                return subprocess.CompletedProcess(command, 0)
            with patch.dict("test_modes.os.environ", {"WHPR_NATIVE_TURBO": "p2", "TILES": "stale",
                                                      "WHPR_PACKED_PALETTES": "0"}), \
                    patch("test_modes.subprocess.run", side_effect=emulate):
                self.assertIsNone(run_scenario("decor_17", "unused-mame", tmp, Path(tmp), 1, 0x2f9000,
                                               extra_env={"T": 2360}, background_speed="turbo", packed_palettes=True))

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

    def test_spike_trap_start_is_stage_specific(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            for name, start in (("trap_19", "2400"), ("trap_18", "2600"), ("stage_19", "2600")):
                def emulate(command, **kwargs):
                    self.assertEqual(kwargs["env"]["T"], start)
                    self.assertEqual(kwargs["env"]["S"], name[-2:])
                    kwargs["stdout"].write(f"WHPR_RESULT {name} PASS\n".encode())
                    return subprocess.CompletedProcess(command, 0)
                with self.subTest(name=name), patch("test_modes.subprocess.run", side_effect=emulate):
                    self.assertIsNone(run_scenario(name, "unused-mame", tmp, output, 1))


if __name__ == "__main__":
    unittest.main()

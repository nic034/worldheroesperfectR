"""Synthetic ROM-free tests for the conservative allocation screen."""
import random
import unittest

import fighter_contract as fc
import roster_allocation_audit as audit
from test_roster_integration_audit import reader_fixture


class IntervalTests(unittest.TestCase):
    def test_padding_runs_do_not_merge_adjacent_different_fill(self):
        self.assertEqual(audit.uniform_runs(bytes.fromhex('120000ffff0042'), 0x100),
                         [(0x101, 0x103), (0x103, 0x105)])

    def test_alignment_is_inward_and_discards_smaller_fragments(self):
        self.assertEqual(audit.word_aligned([(1, 3), (3, 8), (9, 10), (11, 12)]), [(4, 8)])

    def test_exclusion_splits_both_endpoints_and_removes_full_overlap(self):
        self.assertEqual(audit.subtract_intervals([(2, 20), (30, 50), (60, 70)],
                                                  [(8, 12), (1, 4), (19, 40), (59, 71)]),
                         [(4, 8), (12, 19), (40, 50)])

    def test_even_alignment_after_odd_exclusion(self):
        self.assertEqual(audit.word_aligned(audit.subtract_intervals([(0, 12)], [(3, 7)])),
                         [(0, 2), (8, 12)])

    def test_reject_invalid_exclusion(self):
        for interval in [(4, 4), (8, 6)]:
            with self.assertRaises(ValueError):
                audit.subtract_intervals([(2, 20)], [interval])

    def test_intersection_disjoint_order_and_boundaries(self):
        self.assertEqual(audit.intersect_runs([(0, 4), (4, 6), (10, 12)],
                                              [(2, 7), (8, 10), (10, 11)]),
                         [(2, 4), (4, 6), (10, 11)])

    def test_common_windows_different_fill_is_allowed_per_window(self):
        self.assertEqual(audit.common_runs([b'\x11' + b'\x00' * 8 + b'\x22',
                                          b'\x33' + b'\xff' * 8 + b'\x44'], 0x100),
                         [(0x102, 0x108)])

    def test_fill_transition_splits_common_and_bank_one_not_implicitly_added(self):
        self.assertEqual(audit.common_runs([b'\x00' * 12,
                                          b'\xff' * 6 + b'\x00' * 6,
                                          b'\xff' * 12], 0x100),
                         [(0x100, 0x106), (0x106, 0x10c)])

    @staticmethod
    def reference_common_runs(windows, base):
        # Original algorithm: full-window scans, then alignment only at end.
        common = audit.uniform_runs(windows[0], base)
        for window in windows[1:]:
            common = audit.intersect_runs(common, audit.uniform_runs(window, base))
        return audit.word_aligned(common)

    def test_sparse_clipping_matches_original_for_seeded_inputs(self):
        rng = random.Random(20261219)
        for case in range(600):
            length = rng.randrange(0, 257)
            base = rng.randrange(0, 4)
            windows = [bytes(rng.choice((0, 0, 0, 255, 255, 1, 2))
                             for _ in range(length)) for _ in range(rng.randrange(1, 7))]
            with self.subTest(case=case):
                self.assertEqual(audit.common_runs(windows, base),
                                 self.reference_common_runs(windows, base))

    def test_dense_and_fragmented_paths_match_original(self):
        fixtures = [
            [b'\x00' * 8192, b'\xff' * 4096 + b'\x00' * 4096],
            [b'\x00\x00\x01\x01' * 4096, b'\xff\xff\x02\x02' * 4096],
            [b'\x01' * 1024, b'\xff' * 1024],
            [b'\x01' * 1024 + b'\x00' * 8 + b'\x01' * 1024,
             b'\x02' * 1024 + b'\xff' * 4 + b'\x00' * 4 + b'\x02' * 1024,
             b'\x03' * 1024 + b'\x00' * 8 + b'\x03' * 1024],
        ]
        for windows in fixtures:
            for base in (0x100, 0x101):
                self.assertEqual(audit.common_runs(windows, base),
                                 self.reference_common_runs(windows, base))

    def test_reject_empty_or_unequal_windows(self):
        for windows in [[], [b'\x00' * 4, b'\x00' * 6]]:
            with self.assertRaises(ValueError):
                audit.common_runs(windows)

    def test_whole_candidate_intersecting_any_entry_point_is_excluded(self):
        remaining, hits = audit.exclude_runs_with_entries(
            [(2, 8), (10, 20), (22, 30), (32, 40)], [2, 4, 8, 24, 24, 40])
        self.assertEqual(remaining, [(10, 20), (32, 40)])
        self.assertEqual(hits, 3)

    def test_fragmented_total_bytes_do_not_count_as_contiguous_pointer_row(self):
        runs = [(0x1000 * i, 0x1000 * i + fc.CLASS_ROW_SIZE) for i in range(6)]
        self.assertFalse(audit.split_row_possible(runs, []))
        self.assertEqual(audit.summarize_capacities(runs, {"pointer": fc.POINTER_ROW_SIZE}),
                         {"pointer": {"required_bytes": fc.POINTER_ROW_SIZE,
                                      "contiguous_candidate_count": 0}})

    def test_distinct_contiguous_class_and_pointer_candidates(self):
        self.assertTrue(audit.split_row_possible([(0x2000, 0x2000 + fc.CLASS_ROW_SIZE)],
                                                  [(0x210000, 0x210000 + fc.POINTER_ROW_SIZE)]))

    def test_one_run_that_only_fits_pointers_cannot_hold_both(self):
        self.assertFalse(audit.split_row_possible([(0x1000, 0x1000 + fc.POINTER_ROW_SIZE)], []))

    def test_one_run_can_hold_both_only_if_large_enough(self):
        self.assertTrue(audit.split_row_possible([(0x1000, 0x1000 + fc.STATE_ROW_SIZE)], []))

    def test_fragmented_row_screen_is_not_allocation(self):
        runs = [(0x1000 * i, 0x1000 * i + size)
                for i, size in enumerate((512, 512, 512, 384), 1)]
        result = audit.fragmented_shape(runs)
        self.assertTrue(result["fits_four_distinct_padding_runs"])
        self.assertFalse(result["ownership_proven"])
        self.assertFalse(audit.fragmented_shape(runs[:-1])["fits_four_distinct_padding_runs"])

    def test_aligned_address_patterns_include_both_word_offsets(self):
        import struct
        program = bytes.fromhex("fffe") + struct.pack(">II", 0x1000, 0x2000) + bytes.fromhex("fffe")
        # These are data patterns, not necessarily actual program references.
        result = audit.screen_fixed_address_patterns([program, struct.pack(">II", 0x1002, 0)],
                                                     [(0x1000, 0x1200), (0x2000, 0x2200)])
        self.assertEqual([r["aligned_long_pattern_hits"] for r in result], [2, 1])

    def test_report_contains_lengths_and_addresses_not_bytes(self):
        report = audit.report_intervals([(2, 8), (10, 12), (20, 28)], minimum=4, count=1)
        self.assertEqual(report, {
            "largest_bytes": 8, "candidate_minimum_bytes": 4,
            "candidate_count": 2, "largest_candidate_intervals": [
                {"start": "0x14", "end_exclusive": "0x1c", "size_bytes": 8}],
        })


class PipelineTests(unittest.TestCase):
    def test_layout_size_validation(self):
        with self.assertRaisesRegex(ValueError, "compact program layout"):
            audit.audit_cpu_windows(bytes(audit.WINDOW), bytes(audit.WINDOW))

    def test_screen_never_claims_allocation_and_does_not_modify_inputs(self):
        # The existing synthetic reader fixture supplies valid native tables.
        # Add a uniform 1536-byte candidate containing a fixed script entry;
        # the entire candidate must be excluded.
        import struct
        fixed = bytearray(b'\x11' * audit.WINDOW)
        native = reader_fixture()
        fixed[:len(native)] = native
        fixed[0x80000:0x80600] = b'\xff' * 0x600
        # Set an actually referenced fixed script entry inside this pad.
        struct.pack_into('>I', fixed, audit.roster.SCRIPT_TABLE, 0x80002)
        p1 = fixed + bytearray(b'\x22' * audit.WINDOW)
        p2 = bytearray(b'\x33' * 6 * audit.WINDOW)
        before = bytes(p1), bytes(p2)
        report = audit.audit_cpu_windows(p1, p2)
        self.assertFalse(report["selectable"])
        self.assertFalse(report["allocation_proven"])
        self.assertFalse(report["rom_written"])
        self.assertEqual(report["native_script_entry_pointer_hits_excluded"]["fixed"], 1)
        for interval in report["fixed_after_exclusions"]["largest_candidate_intervals"]:
            a, b = int(interval["start"], 16), int(interval["end_exclusive"], 16)
            self.assertFalse(a <= 0x80002 < b)
        self.assertEqual((bytes(p1), bytes(p2)), before)


if __name__ == "__main__":
    unittest.main()

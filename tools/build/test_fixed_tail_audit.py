"""Synthetic fixture for fixed P1 ownership proofs; no native table assets."""
import struct
import unittest

import fixed_tail_audit as audit


def fixture():
    p = bytearray(0x100000)
    for address, sig in audit.SIGNATURES:
        payload = bytes.fromhex(sig)
        p[address:address+len(payload)] = payload
    struct.pack_into(">20I", p, 0x49FF4, *([0x4A044] * 20))
    struct.pack_into(">I", p, 0x5D51C, 0x6472C)
    struct.pack_into(">304I", p, 0x6472C, *([0x64BEC] * 304))
    return p


class FixedTailAuditTests(unittest.TestCase):
    def test_tables_have_owned_id20_intervals_but_no_allocation(self):
        report = audit.audit_fixed(fixture())
        self.assertFalse(report["allocation_proven"])
        self.assertEqual(len(report["decoded_indexed_tables"]), 5)
        for t, (_, base, end, size, _, _, _) in zip(report["decoded_indexed_tables"], audit.TABLES):
            self.assertEqual(t["id20_row"], audit.interval(base+19*size, base+20*size))
            self.assertFalse(t["reuse_allowed"])
        self.assertFalse(report["decoded_indexed_tables"][2]["masked_last_row_inside_observed_table"])

    def test_detect_live_adjacent_tables_and_dispatch(self):
        report = audit.audit_fixed(fixture())
        self.assertTrue(report["one_based_dispatch"]["id20_overlaps_first_routine"])
        self.assertEqual(report["in_place_script_pointer_extension"]["first_record_overlap"]["bytes"], 320)
        self.assertFalse(report["in_place_class_extension"]["safe"])
        self.assertFalse(report["in_place_script_pointer_extension"]["safe"])

    def test_all_context_signatures_are_checked(self):
        for addr, _ in audit.SIGNATURES:
            p = fixture()
            p[addr] ^= 1
            with self.assertRaisesRegex(ValueError, "context mismatch"):
                audit.audit_fixed(p)

    def test_directory_checks_fail_closed(self):
        p = fixture()
        struct.pack_into(">I", p, 0x6472C, 0x64BED)
        with self.assertRaisesRegex(ValueError, "directory geometry"):
            audit.audit_fixed(p)
        p = fixture()
        struct.pack_into(">I", p, 0x49FF4, 0x4A045)
        with self.assertRaisesRegex(ValueError, "fighter dispatch"):
            audit.audit_fixed(p)

    def test_modified_zero_runs_are_rejected(self):
        for _, _, end, _, _, _, start in audit.TABLES:
            p = fixture()
            p[end-1] = 1
            with self.assertRaisesRegex(ValueError, "Changed zero run"):
                audit.audit_fixed(p)

    def test_wrong_window_length_rejected(self):
        with self.assertRaises(ValueError):
            audit.audit_fixed(bytes(100))


if __name__ == "__main__":
    unittest.main()

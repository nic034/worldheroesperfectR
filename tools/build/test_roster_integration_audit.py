"""ROM-free tests for the fail-closed additional-fighter preflight."""

import struct
import unittest

import roster
import roster_integration_audit as r
from test_roster import fixture


def reader_fixture():
    program = fixture()
    for site, _, _, _, prefix_hex, suffix_hex in r.READERS:
        prefix, suffix = bytes.fromhex(prefix_hex), bytes.fromhex(suffix_hex)
        program[site - len(prefix):site] = prefix
        program[site + 6:site + 6 + len(suffix)] = suffix
    return program


def bank_fixture():
    p1, p2 = bytearray(2 * r.WINDOW), bytearray(6 * r.WINDOW)
    for selector in r.COMBAT_SELECTORS:
        data, base = (p1, r.WINDOW) if selector == 0 else (p2, (selector - 1) * r.WINDOW)
        for i, (_, site) in enumerate(r.ATTACK_TABLES):
            table = 0x210000 + i * 0x100
            row = 0x220000 + i * 0x100
            struct.pack_into(">I", data, base + site - 0x200000, table)
            struct.pack_into(">I", data, base + table - 0x200000 + 19 * 4, row)
            start = base + row - 0x200000 + 0x20
            data[start:start + 8] = bytes([selector]) * 8
    return p1, p2


class PreflightTests(unittest.TestCase):
    def test_reader_units(self):
        program = reader_fixture()
        before = bytes(program)
        report = r.audit_readers(program)
        self.assertEqual(len(report["readers"]), 8)
        self.assertEqual([x["site"] for x in report["readers"] if x["index_unit_bytes"] == 4],
                         ["0x153da", "0x154ae"])
        self.assertEqual(report["readers"][2]["id20_first_index_in_reader_units"], 0x7200)
        self.assertEqual(report["readers"][2]["id20_end_exclusive_in_reader_units"], 0x7800)
        self.assertEqual(report["readers"][4]["id20_first_index_in_reader_units"], 0x1C80)
        self.assertEqual(report["readers"][4]["id20_end_exclusive_in_reader_units"], 0x1E00)
        self.assertEqual(bytes(program), before)

    def test_reject_changed_reader_context_even_if_table_opcode_matches(self):
        for site, _, _, _, _, _ in r.READERS:
            for offset in (-1, 6):
                with self.subTest(site=hex(site), offset=offset):
                    program = reader_fixture()
                    program[site + offset] ^= 1
                    with self.assertRaisesRegex(ValueError, "Unknown"):
                        r.audit_readers(program)

    def test_selector_is_read_only_and_disabled(self):
        program = reader_fixture()
        before = bytes(program)
        report = r.audit_selector(program)
        self.assertEqual(report["reservation_bytes"], roster.SELECTOR_RESERVATION_SIZE)
        self.assertFalse(report["id20_reachable_via_cursor"])
        self.assertFalse(report["rom_written"])
        self.assertEqual(bytes(program), before)

    def test_system_attack_group_cannot_be_assigned_to_new_fighter(self):
        p1, p2 = bank_fixture()
        report = r.audit_system_attack_group(p1, p2)
        self.assertEqual([w["selector"] for w in report["combat_windows"]], [0, 2, 3, 4, 5, 6])
        self.assertEqual(report["reserved_group"], 19)
        self.assertEqual(report["trap_attack_ids"], ["0x990", "0x991", "0x992", "0x993"])
        self.assertFalse(report["automatic_group_for_id20_allowed"])

    def test_reject_unexpected_bank_pointer(self):
        p1, p2 = bank_fixture()
        struct.pack_into(">I", p2, r.WINDOW + 0xA0, 0x300000)
        with self.assertRaisesRegex(ValueError, "Invalid bank address"):
            r.audit_system_attack_group(p1, p2)

    def test_reject_missing_dm_trap_records(self):
        p1, p2 = bank_fixture()
        p2[r.WINDOW:2 * r.WINDOW] = p1[r.WINDOW:]
        with self.assertRaisesRegex(ValueError, "DM trap allocation absent"):
            r.audit_system_attack_group(p1, p2)


if __name__ == "__main__":
    unittest.main()

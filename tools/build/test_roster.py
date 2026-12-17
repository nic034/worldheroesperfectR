#!/usr/bin/env python3
"""ROM-free guards for the native tables and the unreachable roster slot."""

import struct
import unittest

import roster as r


ORIGIN = 0x2ED40
CLASS_END = r.CLASS_TABLE + r.NATIVE_STATES
SCRIPT_END = r.SCRIPT_TABLE + r.NATIVE_STATES * 4
POSITION_READER = bytes.fromhex('41fa01982ab010004e75')
DESCRIPTOR_READERS = tuple(range(0x1E322, 0x1E332, 4))


def fixture():
    """Only synthetic table contents and the documented reader signatures."""
    program = bytearray(b'\x5a' * (SCRIPT_END + 0x100))
    program[ORIGIN:ORIGIN + r.SELECTOR_RESERVATION_SIZE] = bytes(r.SELECTOR_RESERVATION_SIZE)
    for sites, opcode, table in (
        (r.CLASS_READERS, b'\x43\xf9', r.CLASS_TABLE),
        (r.SCRIPT_READERS, b'\x20\x79', r.SCRIPT_TABLE_POINTER),
    ):
        for site in sites:
            program[site:site + 6] = opcode + struct.pack('>I', table)
    struct.pack_into('>I', program, r.SCRIPT_TABLE_POINTER, r.SCRIPT_TABLE)
    program[r.CLASS_TABLE:CLASS_END] = bytes(i % 64 for i in range(r.NATIVE_STATES))
    for i in range(r.NATIVE_STATES):
        struct.pack_into('>I', program, r.SCRIPT_TABLE + i * 4, 0x100 if i % 2 else 0x2FFFFE)
    struct.pack_into('>4I', program, r.SELECTOR_DESCRIPTOR, *r.SELECTOR_DIRECTIONS)
    for row, address in enumerate(r.SELECTOR_DIRECTIONS):
        entries = bytes((i + row + 1) % r.SELECTOR_SLOTS for i in range(r.SELECTOR_SLOTS))
        program[address:address + len(entries)] = entries
    for i in range(r.SELECTOR_SLOTS):
        struct.pack_into('>I', program, r.SELECTOR_POSITIONS + i * 4, 0x01000000 + i * 0x1234)
    for pointer in DESCRIPTOR_READERS:
        struct.pack_into('>I', program, pointer, r.SELECTOR_DESCRIPTOR)
    program[0x1E318:0x1E318 + len(POSITION_READER)] = POSITION_READER
    return program


class StateTableAuditTests(unittest.TestCase):
    def test_native_table_size_and_pointer_counts(self):
        program = fixture()
        self.assertEqual(r.NATIVE_STATES, 0x1C80)
        self.assertEqual(CLASS_END, 0x5B904)
        self.assertEqual(SCRIPT_END, 0x6472C)
        before = bytes(program)
        self.assertEqual(r.audit_fighter_state_tables(program), (3648, 3648))
        self.assertEqual(program, before)

    def test_rejects_all_unrecognized_state_table_readers(self):
        for site in r.CLASS_READERS + r.SCRIPT_READERS:
            with self.subTest(site=hex(site)):
                program = fixture()
                program[site + 5] ^= 1
                before = bytes(program)
                with self.assertRaisesRegex(ValueError, 'unexpected fighter state table reader'):
                    r.audit_fighter_state_tables(program)
                self.assertEqual(program, before)

    def test_rejects_bad_script_table_base(self):
        program = fixture()
        struct.pack_into('>I', program, r.SCRIPT_TABLE_POINTER, r.SCRIPT_TABLE + 2)
        with self.assertRaisesRegex(ValueError, 'unexpected fighter script-table address'):
            r.audit_fighter_state_tables(program)

    def test_rejects_invalid_class_at_both_ends(self):
        for address in (r.CLASS_TABLE, CLASS_END - 1):
            with self.subTest(address=hex(address)):
                program = fixture()
                program[address] = 64
                with self.assertRaisesRegex(ValueError, 'invalid native fighter class table'):
                    r.audit_fighter_state_tables(program)

    def test_rejects_invalid_script_pointer(self):
        for pointer in (0, 1, 0x100000, 0x1FFFFE, 0x200001, 0x300000, 0xFFFFFFFF):
            with self.subTest(pointer=hex(pointer)):
                program = fixture()
                struct.pack_into('>I', program, SCRIPT_END - 4, pointer)
                with self.assertRaisesRegex(ValueError, 'fighter script pointer'):
                    r.audit_fighter_state_tables(program)

    def test_accepts_aligned_nonzero_rom_window_boundaries(self):
        program = fixture()
        before = r.audit_fighter_state_tables(program)
        # Row indices 0 and 2 were banked, 1 and 3 fixed: retain their counts.
        for i, pointer in enumerate((0x200000, 2, 0x2FFFFE, 0x0FFFFE)):
            struct.pack_into('>I', program, r.SCRIPT_TABLE + i * 4, pointer)
        self.assertEqual(r.audit_fighter_state_tables(program), before)

    def test_truncation_raises_value_error_not_struct_error(self):
        program = fixture()
        for end in (0, r.CLASS_READERS[0] + 5, CLASS_END - 1,
                    r.SCRIPT_TABLE_POINTER + 3, SCRIPT_END - 4, SCRIPT_END - 1):
            with self.subTest(end=hex(end)):
                with self.assertRaisesRegex(ValueError, 'incomplete'):
                    r.audit_fighter_state_tables(program[:end])


class SelectorReservationTests(unittest.TestCase):
    def test_relocated_tables_preserve_native_rows_and_disable_id_20(self):
        program = fixture()
        original = bytes(program)
        result = r.relocate_selector_tables(program, ORIGIN)
        self.assertEqual(program, original)
        self.assertEqual(len(result), len(original))
        self.assertEqual(r.SELECTOR_RESERVATION_SIZE, 196)
        new_rows = struct.unpack_from('>4I', result, ORIGIN)
        self.assertEqual(new_rows, tuple(ORIGIN + 16 + i * 21 for i in range(4)))
        for old, new in zip(r.SELECTOR_DIRECTIONS, new_rows):
            native = original[old:old + 20]
            self.assertEqual(result[old:old + 20], native)
            self.assertEqual(result[new:new + 20], native)
            self.assertNotIn(20, result[new:new + 20])
            self.assertEqual(result[new + 20], 0)
        positions = ORIGIN + 100
        self.assertEqual(result[positions:positions + 80],
                         original[r.SELECTOR_POSITIONS:r.SELECTOR_POSITIONS + 80])
        self.assertEqual(result[positions + 80:positions + 84], bytes(4))
        helper = ORIGIN + 184
        self.assertEqual(result[helper:helper + 12],
                         bytes.fromhex('41f9') + struct.pack('>I', positions) + bytes.fromhex('2ab010004e75'))
        for pointer in DESCRIPTOR_READERS:
            self.assertEqual(struct.unpack_from('>I', result, pointer)[0], ORIGIN)
        self.assertEqual(result[0x1E318:0x1E322],
                         bytes.fromhex('4ef9') + struct.pack('>I', helper) + bytes.fromhex('4e714e71'))
        changed = {i for i, (old, new) in enumerate(zip(original, result)) if old != new}
        allowed = set(range(ORIGIN, ORIGIN + r.SELECTOR_RESERVATION_SIZE)) | set(range(0x1E318, 0x1E332))
        self.assertTrue(changed)
        self.assertLessEqual(changed, allowed)
        self.assertEqual(r.audit_fighter_state_tables(result), r.audit_fighter_state_tables(original))

    def test_rejects_invalid_reservation_address(self):
        program = fixture()
        for address in (True, '0x2ed40', -2, 0x1FFFE, ORIGIN + 1, len(program), 0x100000):
            with self.subTest(address=address):
                with self.assertRaisesRegex(ValueError, 'word-aligned in fixed P1'):
                    r.relocate_selector_tables(program, address)
        with self.assertRaises(ValueError):
            r.relocate_selector_tables(program[:ORIGIN + r.SELECTOR_RESERVATION_SIZE - 1], ORIGIN)

    def test_rejects_reservation_overlapping_native_tables_even_if_zero(self):
        size = r.SELECTOR_RESERVATION_SIZE
        for address in (r.CLASS_TABLE - 2, CLASS_END, r.SCRIPT_TABLE_POINTER, SCRIPT_END - 2):
            with self.subTest(address=hex(address)):
                program = fixture()
                program[address:address + size] = bytes(size)
                before = bytes(program)
                with self.assertRaisesRegex(ValueError, 'overlaps native fighter data'):
                    r.relocate_selector_tables(program, address)
                self.assertEqual(program, before)

    def test_rejects_occupied_reservation(self):
        for offset in (0, r.SELECTOR_RESERVATION_SIZE - 1):
            with self.subTest(offset=offset):
                program = fixture()
                program[ORIGIN + offset] = 1
                before = bytes(program)
                with self.assertRaisesRegex(ValueError, 'not zero-filled'):
                    r.relocate_selector_tables(program, ORIGIN)
                self.assertEqual(program, before)

    def test_rejects_direction_descriptor_and_invalid_id(self):
        program = fixture()
        program[r.SELECTOR_DESCRIPTOR + 3] ^= 1
        with self.assertRaisesRegex(ValueError, 'unexpected selector direction descriptor'):
            r.relocate_selector_tables(program, ORIGIN)
        for address in r.SELECTOR_DIRECTIONS:
            with self.subTest(address=hex(address)):
                program = fixture()
                program[address + 19] = 20
                with self.assertRaisesRegex(ValueError, 'invalid fighter ID'):
                    r.relocate_selector_tables(program, ORIGIN)

    def test_rejects_unknown_selector_reader_without_modifying_input(self):
        for address in (0x1E318, *DESCRIPTOR_READERS):
            with self.subTest(address=hex(address)):
                program = fixture()
                program[address] ^= 1
                before = bytes(program)
                with self.assertRaisesRegex(ValueError, 'unexpected roster bytes'):
                    r.relocate_selector_tables(program, ORIGIN)
                self.assertEqual(program, before)

    def test_second_relocation_is_rejected(self):
        program = r.relocate_selector_tables(fixture(), ORIGIN)
        with self.assertRaisesRegex(ValueError, 'not zero-filled'):
            r.relocate_selector_tables(program, ORIGIN)

    def test_patch_rejects_mismatch_and_out_of_bounds(self):
        for address, old, new in ((0, b'A', b'BC'), (-1, b'A', b'B'),
                                  (4, b'A', b'B'), (0, b'X', b'B')):
            with self.subTest(address=address, old=old, new=new):
                program = bytearray(b'ABCD')
                before = bytes(program)
                with self.assertRaises(ValueError):
                    r.patch(program, address, old, new)
                self.assertEqual(program, before)


if __name__ == '__main__':
    unittest.main()

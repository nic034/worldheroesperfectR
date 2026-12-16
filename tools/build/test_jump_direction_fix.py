#!/usr/bin/env python3
"""ROM-free regression for the direction-delay fix and source assumptions."""
import unittest
from jump_direction import (CORRECTED, DECODER, ORIGINAL, TABLE, TABLE_SIZE,
                            apply_direction_delay_fix, verify_stock)


class DirectionDelayTests(unittest.TestCase):
    def fixture(self):
        rom = bytearray(b'\x5a' * (DECODER + len(ORIGINAL) + 32))
        rom[TABLE:TABLE + TABLE_SIZE] = bytes(TABLE_SIZE)
        rom[DECODER:DECODER + len(ORIGINAL)] = ORIGINAL
        return rom

    def test_native_table_is_zero(self):
        rom = self.fixture()
        verify_stock(rom)
        for offset in (0, TABLE_SIZE - 1):
            with self.subTest(offset=offset):
                rom[TABLE + offset] = 1
                with self.assertRaisesRegex(ValueError, 'not all zero'):
                    verify_stock(rom)
                rom[TABLE + offset] = 0
        rom[DECODER] ^= 1
        with self.assertRaisesRegex(ValueError, 'Unexpected stock direction decoder'):
            verify_stock(rom)

    def test_only_one_instruction_byte_changes(self):
        rom = self.fixture()
        # The table has been reused by later game patches; do not modify it.
        rom[TABLE:TABLE + TABLE_SIZE] = b'\x99' * TABLE_SIZE
        before = bytes(rom)
        apply_direction_delay_fix(rom)
        self.assertEqual(len(before), len(rom))
        self.assertEqual(rom[DECODER:DECODER + len(CORRECTED)], CORRECTED)
        differences = [i for i, (a, b) in enumerate(zip(before, rom)) if a != b]
        self.assertEqual(differences, [0x2d2af])
        corrected = bytes(rom)
        apply_direction_delay_fix(rom)
        self.assertEqual(rom, corrected)

    def test_unknown_decoder_rejected_without_writing(self):
        rom = self.fixture()
        rom[DECODER] ^= 1
        before = bytes(rom)
        with self.assertRaisesRegex(ValueError, 'Unexpected P1 direction decoder'):
            apply_direction_delay_fix(rom)
        self.assertEqual(rom, before)


if __name__ == '__main__':
    unittest.main()

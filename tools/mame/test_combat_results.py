#!/usr/bin/env python3
"""ROM-free regression for combat packed palette verdicts."""
import unittest
from test_combat_performance import packed_palette_count


class PackedPaletteTests(unittest.TestCase):
    def test_explicit_zero(self):
        self.assertEqual(packed_palette_count('before\nRASTER_PALETTE reserved_attr_writes=0\nafter'), 0)

    def test_missing_duplicate_and_nonzero_reject(self):
        for log in ('', 'RASTER_PALETTE reserved_attr_writes=1',
                    'RASTER_PALETTE reserved_attr_writes=0\nRASTER_PALETTE reserved_attr_writes=0'):
            with self.subTest(log=log):
                with self.assertRaises(ValueError):
                    packed_palette_count(log)


if __name__ == '__main__':
    unittest.main()

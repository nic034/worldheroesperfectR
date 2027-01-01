#!/usr/bin/env python3
"""ROM-free regression for combat packed palette verdicts."""
import unittest
from test_combat_performance import packed_palette_count, raster_timing, enforce_raster_limits


class PackedPaletteTests(unittest.TestCase):
    def test_explicit_zero(self):
        self.assertEqual(packed_palette_count('before\nRASTER_PALETTE reserved_attr_writes=0\nafter'), 0)

    def test_missing_duplicate_and_nonzero_reject(self):
        for log in ('', 'RASTER_PALETTE reserved_attr_writes=1',
                    'RASTER_PALETTE reserved_attr_writes=0\nRASTER_PALETTE reserved_attr_writes=0'):
            with self.subTest(log=log):
                with self.assertRaises(ValueError):
                    packed_palette_count(log)


class CombatRasterLimits(unittest.TestCase):
    def test_require_real_timing(self):
        line='RASTER_TIMING timer_reload=0301 max_ack_to_write=1022'
        self.assertEqual(raster_timing(line),dict(timer_reload='0301',max_ack_to_write=1022))
        for log in ('', line+'\n'+line, line.replace('1022','0')):
            with self.assertRaises(ValueError): raster_timing(log)

    def test_gate_independent(self):
        raster=dict(max_px=5,bad_frames_gt8=0,max_ack_to_write=1022)
        enforce_raster_limits(raster,5,1022)
        for override in (dict(max_px=6),dict(bad_frames_gt8=1),dict(max_ack_to_write=1023)):
            with self.assertRaises(ValueError):
                enforce_raster_limits(raster | override,5,1022)


if __name__ == '__main__':
    unittest.main()

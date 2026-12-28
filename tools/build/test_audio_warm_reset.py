"""Structural tests without external ROMs; runtime tests are separate."""
import unittest
from audio_warm_reset import apply_warm_reset_preload


def fixture():
    m = bytearray(b'\xff' * 0x1000)
    for position, data in (
        (0x0019, 'cd67013e081801'),
        (0x0021, 'db0b2100801801'),
        (0x003b, '0000000000'),
        (0x0069, '3e02db0bc9'),
        (0x0dba, 'cd5300'),
    ):
        d = bytes.fromhex(data)
        m[position:position + len(d)] = d
    return m


class WarmResetTests(unittest.TestCase):
    def test_patch_only_reserved_stub_and_call(self):
        m = fixture()
        expected = m[:]
        expected[0x003b:0x0040] = bytes.fromhex('cd530018dc')
        expected[0x0dba:0x0dbd] = bytes.fromhex('cd3b00')
        apply_warm_reset_preload(m)
        self.assertEqual(m, expected)

    def test_reject_different_driver_without_partial_write(self):
        for addr in (0x0019, 0x0021, 0x003b, 0x0069, 0x0dba):
            m = fixture()
            m[addr] ^= 1
            old = m[:]
            with self.assertRaises(ValueError):
                apply_warm_reset_preload(m)
            self.assertEqual(m, old)


if __name__ == '__main__':
    unittest.main()

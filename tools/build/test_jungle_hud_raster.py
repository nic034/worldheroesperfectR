#!/usr/bin/env python3
"""ROM-free guards for the Jungle-only selector-4 installer."""
import hashlib
import unittest

import jungle_hud_raster as j


class JungleHudRasterTests(unittest.TestCase):
    def setUp(self):
        self.bank = bytearray([0xA5]) * j.BANK_SIZE
        self.bank[j.HOOK:j.HOOK+len(j.OLD_HOOK)] = j.OLD_HOOK
        self.bank[j.BUSY_COMPARE:j.BUSY_COMPARE+len(j.OLD_COMPARE)] = j.OLD_COMPARE
        self.bank[j.CAVE:j.CAVE_END] = b'\xff' * (j.CAVE_END-j.CAVE)

    def test_patch_only_installer_and_hook(self):
        expected = bytearray(self.bank)
        expected[j.HOOK:j.HOOK+len(j.NEW_HOOK)] = j.NEW_HOOK
        expected[j.CAVE:j.CAVE+len(j.PAYLOAD)] = j.PAYLOAD
        self.assertEqual(j.patch_bank(self.bank), expected)
        self.assertEqual(j.word_swap(j.word_swap(expected)), expected)
        self.assertEqual(hashlib.sha256(j.PAYLOAD).hexdigest(),
                         '707f7f5bd95cfb4fcfb444d581ede6f0d878bee2a158fa3f443c539a91a4e382')
        self.assertEqual(j.patch_bank(self.bank)[j.BUSY_COMPARE:j.BUSY_COMPARE+6],
                         j.OLD_COMPARE)

    def test_reject_modified_hook_or_classifier(self):
        for offset in (j.HOOK, j.BUSY_COMPARE):
            with self.subTest(offset=offset):
                wrong = bytearray(self.bank)
                wrong[offset] ^= 1
                with self.assertRaises(ValueError):
                    j.patch_bank(wrong)

    def test_reject_occupied_unused_tail(self):
        wrong = bytearray(self.bank)
        wrong[j.CAVE_END-1] = 0
        with self.assertRaises(ValueError):
            j.patch_bank(wrong)

    def test_reject_unpinned_input_and_short_bank(self):
        with self.assertRaises(ValueError):
            j.correct(bytes(self.bank))
        with self.assertRaises(ValueError):
            j.patch_bank(self.bank[:-2])


if __name__ == '__main__':
    unittest.main()

#!/usr/bin/env python3
"""ROM-free guards for the stage-local Jungle BE1C/BE1E extension."""
import unittest
import jungle_be1_raster as j


class JungleBe1RasterTests(unittest.TestCase):
    def setUp(self):
        self.bank = bytearray([0xA5]) * j.BANK_SIZE
        self.bank[j.HOOK:j.HOOK+len(j.OLD_HOOK)] = j.OLD_HOOK
        self.bank[j.BUSY_COMPARE:j.BUSY_COMPARE+len(j.OLD_COMPARE)] = j.OLD_COMPARE
        self.bank[j.NATIVE_CLASSIFIER:j.NATIVE_CLASSIFIER+len(j.OLD_NATIVE)] = j.OLD_NATIVE
        self.bank[j.CAVE:j.CAVE+len(j.OLD_INSTALL)] = j.OLD_INSTALL
        tail = j.CAVE + len(j.OLD_INSTALL)
        self.bank[tail:j.CAVE_END] = b'\xff' * (j.CAVE_END-tail)
        self.classifier = bytearray([0x5A]) * (j.CLASSIFIER_END-j.CLASSIFIER)
        self.classifier[j.BE_BRANCH:j.BE_BRANCH+2] = j.OLD_BE_BRANCH

    def test_patch_only_reserved_tail(self):
        clone = bytearray(self.classifier)
        clone[j.BE_BRANCH:j.BE_BRANCH+2] = j.NEW_BE_BRANCH
        expected = bytearray(self.bank)
        payload = j.NEW_INSTALL + clone + j.TAIL
        expected[j.CAVE:j.CAVE+len(payload)] = payload
        self.assertEqual(len(payload), j.PAYLOAD_SIZE)
        self.assertEqual(j.patch_bank(self.bank, self.classifier, payload), expected)
        self.assertEqual(j.patch_bank(self.bank, self.classifier), expected)
        self.assertEqual(j.word_swap(j.word_swap(expected)), expected)

    def test_guard_pinned_native_sites_and_cave(self):
        for offset in (j.HOOK, j.BUSY_COMPARE, j.NATIVE_CLASSIFIER, j.CAVE,
                       j.CAVE+len(j.OLD_INSTALL), j.CAVE_END-1):
            with self.subTest(offset=offset):
                bad = bytearray(self.bank)
                bad[offset] ^= 1
                before = bytes(bad)
                with self.assertRaises(ValueError):
                    j.patch_bank(bad, self.classifier)
                self.assertEqual(bad, before)

    def test_guard_classifier_size_and_branch(self):
        with self.assertRaises(ValueError):
            j.patch_bank(self.bank, self.classifier[:-1])
        bad = bytearray(self.classifier)
        bad[j.BE_BRANCH] ^= 1
        with self.assertRaises(ValueError):
            j.patch_bank(self.bank, bad)

    def test_guard_assembled_payload_and_reapplication(self):
        good = j.expected_payload(self.classifier)
        bad = bytearray(good)
        bad[-1] ^= 1
        for blob in (good[:-1], good+b'\xff', bad):
            with self.subTest(length=len(blob)):
                with self.assertRaises(ValueError):
                    j.patch_bank(self.bank, self.classifier, blob)
        with self.assertRaises(ValueError):
            j.patch_bank(j.patch_bank(self.bank, self.classifier), self.classifier)

    def test_guard_unpinned_inputs_and_sizes(self):
        with self.assertRaises(ValueError):
            j.patch_bank(self.bank[:-2], self.classifier)
        with self.assertRaises(ValueError):
            j.word_swap(b'\x00')
        with self.assertRaises(ValueError):
            j.correct(bytes(2*j.BANK_SIZE), bytes(6*j.BANK_SIZE))


if __name__ == '__main__':
    unittest.main()

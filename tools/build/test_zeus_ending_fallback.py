"""Check the Zeus credits fallback against a pinned ROM pair when available."""

import hashlib
import unittest
from pathlib import Path
from zipfile import ZipFile

from zeus_ending_fallback import (
    ENDING_CALL, ENDING_HELPER, HELPER, ORIGINAL_JSR, ORIGINAL_PREVIEW_BODY,
    ORIGINAL_PREVIEW_PROLOGUE,
    ZEUS_ENDING_ENTRY, ZEUS_ENDING_POINTER,
    apply_ending_bank_handoff, apply_zeus_credits_fallback,
)


ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / "work/campaign_reset/candidate/whpdm.zip"
SCRATCH = ROOT / "work/boss-dispatch/zeus-rts/whpdm.zip"
HELPER_SCRATCH = ROOT / "work/boss-dispatch/jack_camera_helper/whpdm.zip"
BASELINE_SHA1 = "7254d41c9351beabc21aaf56396b4f44b29f0cd3"
SCRATCH_SHA1 = "34056f2853df834d4af72aec0ec82d729c5b3873"
HELPER_SHA1 = "c883ff8a8e0a0e1b09b658ebcc1339e668376731"


def cpu_order(raw):
    data = bytearray(raw)
    data[::2], data[1::2] = raw[1::2], raw[::2]
    return data


def synthetic_fixed():
    data = bytearray(0x20122)
    data[ZEUS_ENDING_POINTER:ZEUS_ENDING_POINTER + 4] = bytes.fromhex("0002011c")
    data[ZEUS_ENDING_ENTRY:ZEUS_ENDING_ENTRY + 6] = ORIGINAL_JSR
    return data


def synthetic_handoff_fixed():
    data = synthetic_fixed()
    data.extend(bytes(0x201C2 - len(data)))
    data[0x200FC:0x20100] = bytes.fromhex("0002011c")
    data[0x200E8:0x200EC] = bytes.fromhex("000201be")
    data[0x2007C:0x2007E] = bytes.fromhex("4e90")
    data[ENDING_CALL:ENDING_CALL + 12] = bytes.fromhex("4eb9000200284eb90002ac98")
    data[ENDING_HELPER:ENDING_HELPER + 26] = (ORIGINAL_PREVIEW_BODY
                                              + ORIGINAL_PREVIEW_PROLOGUE)
    return data


class ZeusEndingFallbackTests(unittest.TestCase):
    def test_length_neutral_opcode_replacement(self):
        original = synthetic_fixed()
        changed = original.copy()
        apply_zeus_credits_fallback(changed)
        self.assertEqual(changed[ZEUS_ENDING_ENTRY:ZEUS_ENDING_ENTRY + 6],
                         bytes.fromhex("4e750000d1c2"))
        self.assertEqual([index for index, (a, b) in enumerate(zip(original, changed)) if a != b],
                         [ZEUS_ENDING_ENTRY + 1])

    def test_unknown_original_opcode_or_pointer_is_rejected_without_write(self):
        for address, expected in ((ZEUS_ENDING_ENTRY + 2, "original Zeus ending JSR"),
                                  (ZEUS_ENDING_POINTER + 3, "Zeus ending pointer")):
            data = synthetic_fixed()
            data[address] ^= 1
            before = data.copy()
            with self.subTest(address=hex(address)), self.assertRaisesRegex(AssertionError, expected):
                apply_zeus_credits_fallback(data)
            self.assertEqual(data, before)

    def test_pinned_scratch_rom_matches_source_delta_and_other_endings(self):
        if not BASELINE.is_file() or not SCRATCH.is_file():
            self.skipTest("local campaign and Zeus scratch ROM fixtures unavailable")
        with ZipFile(BASELINE) as archive:
            baseline_raw = archive.read("whpr-p1.p1")
        with ZipFile(SCRATCH) as archive:
            scratch_raw = archive.read("whpr-p1.p1")
        self.assertEqual(hashlib.sha1(baseline_raw).hexdigest(), BASELINE_SHA1)
        self.assertEqual(hashlib.sha1(scratch_raw).hexdigest(), SCRATCH_SHA1)
        baseline, scratch = cpu_order(baseline_raw), cpu_order(scratch_raw)
        self.assertEqual(len(baseline), len(scratch))
        generated = baseline.copy()
        apply_zeus_credits_fallback(generated)
        self.assertEqual(generated, scratch)
        self.assertEqual([index for index, (a, b) in enumerate(zip(baseline, scratch)) if a != b],
                         [ZEUS_ENDING_ENTRY + 1])
        table = slice(0x2009C, 0x2009C + 19 * 4)
        self.assertEqual(baseline[table], scratch[table])
        for fighter in range(19):
            if fighter == 16:
                continue
            entry = int.from_bytes(baseline[0x2009C + 4 * fighter:0x200A0 + 4 * fighter], "big")
            with self.subTest(fighter=fighter + 1):
                self.assertEqual(baseline[entry:entry + 16], scratch[entry:entry + 16])

    def test_synchronous_handoff_is_length_neutral_and_keeps_shared_credits(self):
        original = synthetic_handoff_fixed()
        changed = original.copy()
        apply_zeus_credits_fallback(changed)
        apply_ending_bank_handoff(changed)
        self.assertEqual(len(changed), len(original))
        self.assertEqual(changed[ENDING_CALL:ENDING_CALL + 12],
                         bytes.fromhex("4eb90002011e4eb90002ac98"))
        self.assertEqual(changed[ENDING_HELPER:ENDING_HELPER + 26], HELPER)
        self.assertEqual(HELPER[6:8], bytes.fromhex("650a"))
        self.assertEqual(HELPER[14:18], bytes.fromhex("426e020e"))
        self.assertEqual(changed[ZEUS_ENDING_ENTRY:ZEUS_ENDING_ENTRY + 2],
                         bytes.fromhex("4e75"))

    def test_handoff_rejects_modified_preview_or_dispatch_before_writing(self):
        for address, expected in ((ENDING_HELPER + 4, "Zeus preview body changed"),
                                  (ENDING_HELPER + 23, "Zeus preview body changed"),
                                  (ENDING_CALL + 5, "ending and shared-credits calls changed"),
                                  (0x200FC + 3, "secondary Zeus preview pointer changed")):
            data = synthetic_handoff_fixed()
            apply_zeus_credits_fallback(data)
            data[address] ^= 1
            before = data.copy()
            with self.subTest(address=hex(address)), self.assertRaisesRegex(AssertionError, expected):
                apply_ending_bank_handoff(data)
            self.assertEqual(data, before)

    def test_pinned_helper_rom_matches_source_and_retains_other_endings(self):
        if not BASELINE.is_file() or not HELPER_SCRATCH.is_file():
            self.skipTest("local campaign and helper scratch ROM fixtures unavailable")
        with ZipFile(BASELINE) as archive:
            baseline_raw = archive.read("whpr-p1.p1")
        with ZipFile(HELPER_SCRATCH) as archive:
            scratch_raw = archive.read("whpr-p1.p1")
        self.assertEqual(hashlib.sha1(baseline_raw).hexdigest(), BASELINE_SHA1)
        self.assertEqual(hashlib.sha1(scratch_raw).hexdigest(), HELPER_SHA1)
        baseline, scratch = cpu_order(baseline_raw), cpu_order(scratch_raw)
        generated = baseline.copy()
        apply_zeus_credits_fallback(generated)
        apply_ending_bank_handoff(generated)
        self.assertEqual(generated, scratch)
        self.assertEqual(baseline[0x2009C:0x2009C + 19 * 4],
                         scratch[0x2009C:0x2009C + 19 * 4])
        changed = [address for address, (old, new) in enumerate(zip(baseline, scratch))
                   if old != new]
        self.assertTrue(changed)
        self.assertTrue(all(address in (ENDING_CALL + 4, ENDING_CALL + 5,
                                        ZEUS_ENDING_ENTRY + 1)
                            or ENDING_HELPER <= address < ENDING_HELPER + 26
                            for address in changed))
        for fighter in range(19):
            if fighter == 16:
                continue
            entry = int.from_bytes(baseline[0x2009C + 4 * fighter:0x200A0 + 4 * fighter], "big")
            with self.subTest(fighter=fighter + 1):
                self.assertEqual(baseline[entry:entry + 16], scratch[entry:entry + 16])


if __name__ == "__main__":
    unittest.main()

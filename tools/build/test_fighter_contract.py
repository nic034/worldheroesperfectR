"""Synthetic-only tests for the dormant fighter-row structural contract."""

from dataclasses import replace
import hashlib
import unittest

from fighter_contract import (
    CLASS_ROW_SIZE, COMBAT_WINDOWS, DISPATCH_REQUIREMENTS, EXTENDED_STATE_COUNT,
    FIXED_WINDOW, NATIVE_STATE_COUNT, POINTER_ROW_SIZE, RESOURCE_REQUIREMENTS,
    STATES_PER_FIGHTER, STATE_ROW_SIZE, ScriptPayload, ScriptReservation,
    StateRow, fighter_state_index, route_state_index, validate_state_contract,
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


# Deliberately synthetic byte payloads, not animation scripts from a game.
def payload(window, address, data=b'\xa5\x5a' * 3):
    return ScriptPayload(window, address, data, digest(data))


class FighterRowTests(unittest.TestCase):
    def test_native_and_reserved_index_routing(self):
        self.assertEqual(NATIVE_STATE_COUNT, 0x1C80)
        self.assertEqual(EXTENDED_STATE_COUNT, 0x1E00)
        for fighter in range(1, 21):
            for state in range(STATES_PER_FIGHTER):
                index = fighter_state_index(fighter, state)
                self.assertEqual(index, (fighter - 1) * 384 + state)
                expected = ('native', index) if fighter <= 19 else ('extension', state)
                self.assertEqual(route_state_index(index), expected)
        self.assertEqual(fighter_state_index(1, 0), 0)
        self.assertEqual(fighter_state_index(19, 383), 0x1C7F)
        self.assertEqual(fighter_state_index(20, 0), 0x1C80)
        self.assertEqual(fighter_state_index(20, 383), 0x1DFF)

    def test_invalid_fighter_or_state_never_aliases_another_row(self):
        for fighter in (0, -1, 21, True, 20.0, '20'):
            with self.subTest(fighter=fighter), self.assertRaises(ValueError):
                fighter_state_index(fighter, 0)
        for state in (-1, 384, True, 1.0, '1'):
            with self.subTest(state=state), self.assertRaises(ValueError):
                fighter_state_index(20, state)
        for index in (-1, EXTENDED_STATE_COUNT, True, 1.0, '1'):
            with self.subTest(index=index), self.assertRaises(ValueError):
                route_state_index(index)

    def test_exact_row_shape_endianness_and_immutability(self):
        classes = bytearray([0, 63] * 192)
        pointers = [0x400, 0x200800] * 192
        row = StateRow(classes, pointers)
        classes[0] = 63
        pointers[0] = 0x200800
        self.assertIsInstance(row.classes, bytes)
        self.assertIsInstance(row.pointers, tuple)
        self.assertEqual(len(row.class_bytes()), CLASS_ROW_SIZE)
        self.assertEqual(len(row.pointer_bytes()), POINTER_ROW_SIZE)
        raw = row.encode()
        self.assertEqual(len(raw), STATE_ROW_SIZE)
        self.assertEqual(len(raw), 1920)
        self.assertEqual(raw[:2], b'\x00\x3f')
        self.assertEqual(raw[384:392], bytes.fromhex('0000040000200800'))
        self.assertEqual(StateRow.decode(raw), row)
        self.assertEqual(StateRow.decode(raw).encode(), raw)
        for bad in (raw[:-1], raw + b'\x00', bytearray(raw), 'not bytes'):
            with self.assertRaises(ValueError):
                StateRow.decode(bad)

    def test_invalid_row_counts_and_class_values(self):
        for class_count, pointer_count in ((383, 384), (385, 384), (384, 383), (384, 385)):
            with self.subTest(class_count=class_count, pointer_count=pointer_count), self.assertRaises(ValueError):
                StateRow([0] * class_count, [0x400] * pointer_count)
        for bad in (-1, 64, 255, True, 1.0, '1'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                StateRow([bad] + [0] * 383, [0x400] * 384)
        raw = bytes([64]) + bytes(383) + StateRow(bytes(384), [0x400] * 384).pointer_bytes()
        with self.assertRaises(ValueError):
            StateRow.decode(raw)

    def test_invalid_script_pointer(self):
        for bad in (0, 1, -2, True, 2.0, '2', 0x100000, 0x1FFFFE,
                    0x200001, 0x300000, 0x1000000, 2**32):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                StateRow(bytes(384), [bad] + [0x400] * 383)
        for good in (2, 0xFFFFE, 0x200000, 0x2FFFFE):
            self.assertEqual(StateRow(bytes(384), [good] * 384).pointers[0], good)


class ScriptContractTests(unittest.TestCase):
    def setUp(self):
        self.row = StateRow(bytes(384), [0x400] + [0x200800] * 383)
        self.windows = (FIXED_WINDOW, *COMBAT_WINDOWS)
        self.source = {window: digest(f'synthetic source {window}'.encode()) for window in self.windows}
        self.evidence = digest(b'synthetic independent allocation audit reference')
        self.reservations = [
            ScriptReservation(window, self.address(window), self.address(window) + 32,
                              self.source[window], self.evidence)
            for window in self.windows
        ]
        self.scripts = [payload(window, self.address(window), bytes([i, 0x5A]) * 3)
                        for i, window in enumerate(self.windows)]

    @staticmethod
    def address(window):
        return 0x400 if window == FIXED_WINDOW else 0x200800

    def validate(self, row=None, reservations=None, scripts=None, source=None, **kwargs):
        return validate_state_contract(
            self.row if row is None else row,
            self.reservations if reservations is None else reservations,
            self.scripts if scripts is None else scripts,
            self.source if source is None else source,
            **kwargs,
        )

    def test_fixed_and_all_combat_banks_covered_but_not_activated(self):
        self.assertEqual(COMBAT_WINDOWS, (0, 2, 3, 4, 5, 6))
        report = self.validate()
        self.assertEqual(report.fixed_entries, 1)
        self.assertEqual(report.banked_entries, 383)
        self.assertEqual(report.distinct_owned_payloads, 7)
        self.assertEqual(report.missing_resource_evidence, RESOURCE_REQUIREMENTS)
        self.assertEqual(report.missing_dispatch_evidence, DISPATCH_REQUIREMENTS)
        self.assertFalse(report.all_evidence_referenced)
        self.assertFalse(report.activation_allowed)
        with self.assertRaisesRegex(ValueError, 'missing integration evidence'):
            report.require_all_evidence()

    def test_all_fixed_row_does_not_require_banked_scripts(self):
        row = StateRow(bytes(384), [0x400] * 384)
        report = self.validate(row=row, reservations=self.reservations[:1],
                               scripts=self.scripts[:1], source={FIXED_WINDOW: self.source[FIXED_WINDOW]})
        self.assertEqual((report.fixed_entries, report.banked_entries, report.distinct_owned_payloads),
                         (384, 0, 1))
        self.assertFalse(report.activation_allowed)

    def test_all_banked_row_requires_distinct_per_window_ownership(self):
        row = StateRow(bytes(384), [0x200800] * 384)
        report = self.validate(row=row, reservations=self.reservations[1:],
                               scripts=self.scripts[1:], source={w: self.source[w] for w in COMBAT_WINDOWS})
        self.assertEqual((report.fixed_entries, report.banked_entries, report.distinct_owned_payloads),
                         (0, 384, 6))
        self.assertFalse(report.activation_allowed)

    def test_missing_one_script_in_any_window_is_rejected(self):
        for window in self.windows:
            with self.subTest(window=window), self.assertRaisesRegex(ValueError, 'missing script ownership/coverage'):
                self.validate(scripts=[s for s in self.scripts if s.window != window])

    def test_missing_one_reservation_in_any_window_is_rejected(self):
        for window in self.windows:
            with self.subTest(window=window), self.assertRaisesRegex(ValueError, 'outside its audited reservation'):
                self.validate(reservations=[r for r in self.reservations if r.window != window])

    def test_missing_or_mismatched_fingerprint(self):
        for window in self.windows:
            with self.subTest(window=window):
                missing = dict(self.source)
                del missing[window]
                with self.assertRaisesRegex(ValueError, 'missing or mismatching source fingerprint'):
                    self.validate(source=missing)
                wrong = dict(self.source)
                wrong[window] = digest(b'different source')
                with self.assertRaisesRegex(ValueError, 'missing or mismatching source fingerprint'):
                    self.validate(source=wrong)

    def test_source_hash_syntax_and_unknown_window(self):
        for bad in ('', '0' * 63, 'Z' * 64, 'A' * 64, 1):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.validate(source={**self.source, FIXED_WINDOW: bad})
        for bad_window in (1, 7, -1, '0', 'menu', True):
            with self.subTest(bad_window=bad_window), self.assertRaises(ValueError):
                self.validate(source={**self.source, bad_window: self.evidence})

    def test_invalid_reservation_window_alignment_and_bounds(self):
        for window, start, end in ((1, 0x200800, 0x200820), (False, 0x200800, 0x200820),
                                   (FIXED_WINDOW, 0, 2), (FIXED_WINDOW, 0x400, 0x400),
                                   (FIXED_WINDOW, 0x401, 0x420), (FIXED_WINDOW, 0x400, 0x421),
                                   (FIXED_WINDOW, 0xFFFFE, 0x100002), (0, 0x1FFFFE, 0x200002),
                                   (6, 0x2FFFFE, 0x300002), (FIXED_WINDOW, True, 2)):
            with self.subTest(window=window, start=start, end=end), self.assertRaises(ValueError):
                ScriptReservation(window, start, end, self.evidence, self.evidence)
        with self.assertRaises(ValueError):
            ScriptReservation(FIXED_WINDOW, 0x400, 0x420, self.evidence, 'not a digest')

    def test_overlap_within_same_window_rejected(self):
        overlapping = replace(self.reservations[0], start=0x410, end=0x430)
        with self.assertRaisesRegex(ValueError, 'overlapping script reservations'):
            self.validate(reservations=[*self.reservations, overlapping])
        with self.assertRaisesRegex(ValueError, 'duplicate script entry'):
            self.validate(scripts=[*self.scripts, self.scripts[0]])
        with self.assertRaisesRegex(ValueError, 'overlapping script payloads'):
            self.validate(scripts=[*self.scripts, payload(FIXED_WINDOW, 0x402)])

    def test_adjacent_reservations_and_scripts_can_be_disjoint(self):
        first = replace(self.reservations[0], end=0x406)
        second = replace(self.reservations[0], start=0x406)
        row = StateRow(bytes(384), [0x400, 0x406] + [0x200800] * 382)
        report = self.validate(row=row,
                               reservations=[first, second, *self.reservations[1:]],
                               scripts=[*self.scripts, payload(FIXED_WINDOW, 0x406)])
        self.assertEqual(report.distinct_owned_payloads, 8)

    def test_script_cannot_cross_its_reservation_end(self):
        script = payload(FIXED_WINDOW, 0x400, bytes(34))
        with self.assertRaisesRegex(ValueError, 'outside its audited reservation'):
            self.validate(scripts=[script, *self.scripts[1:]])

    def test_pointer_into_payload_interior_not_a_valid_entry(self):
        row = StateRow(bytes(384), [0x402] + [0x200800] * 383)
        with self.assertRaisesRegex(ValueError, 'missing script ownership/coverage'):
            self.validate(row=row)

    def test_unreferenced_payload_rejected(self):
        with self.assertRaisesRegex(ValueError, 'unreferenced script payloads'):
            self.validate(scripts=[*self.scripts, payload(FIXED_WINDOW, 0x410)])

    def test_script_payload_must_be_hashed_and_word_aligned(self):
        for data in (b'', b'\x00', bytearray(b'\x00\x00'), 'bytes'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                ScriptPayload(FIXED_WINDOW, 0x400, data, self.evidence)
        with self.assertRaisesRegex(ValueError, 'SHA-256 mismatch'):
            ScriptPayload(FIXED_WINDOW, 0x400, b'\x00\x00', self.evidence)
        with self.assertRaises(ValueError):
            payload(FIXED_WINDOW, 0x401)
        with self.assertRaises(ValueError):
            payload(6, 0x2FFFFE)
        with self.assertRaises(ValueError):
            payload(1, 0x200800)

    def test_record_types_are_required(self):
        with self.assertRaises(ValueError):
            self.validate(row=self.row.encode())
        with self.assertRaises(ValueError):
            self.validate(scripts=[object()])
        with self.assertRaises(ValueError):
            self.validate(reservations=[object()])
        with self.assertRaises(ValueError):
            self.validate(source=[])

    def test_evidence_reference_types_and_categories(self):
        with self.assertRaisesRegex(ValueError, 'unknown resource evidence category'):
            self.validate(resource_evidence={'invented_resource': self.evidence})
        with self.assertRaisesRegex(ValueError, 'unknown dispatch evidence category'):
            self.validate(dispatch_evidence={'invented_dispatch': self.evidence})
        with self.assertRaises(ValueError):
            self.validate(resource_evidence={RESOURCE_REQUIREMENTS[0]: 'invalid'})
        with self.assertRaises(ValueError):
            self.validate(dispatch_evidence=[])
        report = self.validate(resource_evidence={RESOURCE_REQUIREMENTS[0]: self.evidence})
        self.assertEqual(report.missing_resource_evidence, RESOURCE_REQUIREMENTS[1:])
        self.assertEqual(report.missing_dispatch_evidence, DISPATCH_REQUIREMENTS)
        self.assertFalse(report.all_evidence_referenced)

    def test_complete_references_do_not_prove_content_or_enable_activation(self):
        report = self.validate(resource_evidence={key: self.evidence for key in RESOURCE_REQUIREMENTS},
                               dispatch_evidence={key: self.evidence for key in DISPATCH_REQUIREMENTS})
        report.require_all_evidence()
        self.assertTrue(report.all_evidence_referenced)
        self.assertFalse(report.activation_allowed)


if __name__ == '__main__':
    unittest.main()

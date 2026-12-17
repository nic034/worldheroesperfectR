"""Synthetic collision-reader and split-page tests; no game data required."""
from dataclasses import replace
import struct
import unittest

import collision_dispatch as c
from test_attack_contract import synthetic_windows


def synthetic_program():
    fixed = bytearray(c.BANK_SIZE)
    for abi in c.FIXED_READERS:
        start, code = abi.checked_context()
        fixed[start:start + len(code)] = code
    windows = {}
    start, code = c.DIRECT_BANK_READER.checked_context()
    offset = start - c.BANK_START
    for selector, data in synthetic_windows().items():
        bank = bytearray(data)
        bank[offset:offset + len(code)] = code
        windows[selector] = bytes(bank)
    return bytes(fixed), windows, bytes(c.BANK_SIZE)


def changed(source, offset, data):
    new = bytearray(source)
    new[offset:offset + len(data)] = data
    return bytes(new)


class ReaderAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixed, cls.windows, cls.selector = synthetic_program()

    def audit(self, *, fixed=None, windows=None, selector=None):
        return c.audit_collision_readers(
            self.fixed if fixed is None else fixed,
            self.windows if windows is None else windows,
            self.selector if selector is None else selector,
        )

    def test_explicit_census_and_memory_formula(self):
        report = self.audit()
        self.assertEqual(report['fixed_header_readers'], 20)
        self.assertEqual(report['masked_fixed_readers'], 7)
        self.assertEqual(report['physical_explicit_reader_instances'], 26)
        self.assertEqual(report['group20_page_bytes'], 512)
        self.assertEqual(report['group20_attack_rows_bytes_per_window'], 2240)
        self.assertEqual(report['split_reservations_bytes_per_window'], 2752)
        self.assertEqual(report['combined_reservations_bytes_per_window'], 12992)
        self.assertEqual(report['reservation_savings_bytes_per_window'], 10240)
        self.assertTrue(report['combined_relocation_requires_direct_literal_retarget'])
        for key in ('ownership_proven', 'masked_reader_reachability_resolved',
                    'indirect_reader_reachability_proven', 'runtime_timing_measured',
                    'activation_allowed', 'rom_written'):
            self.assertFalse(report[key])

    def test_common_page_screen_never_claims_ownership(self):
        screen = c.common_page_screen(self.windows)
        self.assertGreater(screen['common_page_sized_uniform_runs'], 0)
        self.assertFalse(screen['ownership_proven'])
        self.assertFalse(screen['candidate_selected'])
        for item in screen['page_sized_run_intervals']:
            start, end = int(item['start'], 16), int(item['end_exclusive'], 16)
            self.assertGreaterEqual(end - start, c.PAGE_BYTES)
            self.assertEqual(start % 2, 0)
            self.assertEqual(end % 2, 0)
            for low, high in c.PROTECTED_RANGES:
                self.assertFalse(start < high and low < end)

    def test_instruction_families_independent_opcode_examples(self):
        first = c.FIXED_READERS[0]
        self.assertEqual(first.index_setup(), struct.pack('>HHHH', 0x302D, 0x60F8, 0xD040, 0xD040))
        # Verify independent decoding across D1/D5, pre-scaled D0 and A0 setup,
        # not just an audit fixture generated from the same model.
        self.assertEqual(c.FIXED_READERS[2].index_setup(), struct.pack('>HHH', 0x322D, 0x60F8, 0xE549))
        self.assertEqual(c.FIXED_READERS[12].index_setup(), struct.pack('>HHH', 0x3A28, 0x0040, 0xE54D))
        self.assertEqual(c.FIXED_READERS[1].checked_context()[0], 0x0495E6)
        self.assertEqual(c.DIRECT_BANK_READER.checked_context()[0], 0x201E92)
        self.assertEqual(c.FIXED_READERS[14].a0_setup, 8)
        self.assertEqual(c.FIXED_READERS[15].a0_setup, 12)

    def test_every_fixed_context_is_verified(self):
        for abi in c.FIXED_READERS:
            begin, code = abi.checked_context()
            with self.subTest(site=hex(abi.site)), self.assertRaisesRegex(ValueError, 'ABI mismatch'):
                self.audit(fixed=changed(self.fixed, begin, bytes([code[0] ^ 1])))

    def test_prescaled_and_indexed_fetch_context_reject_edits(self):
        for abi in (c.FIXED_READERS[1], c.FIXED_READERS[12], c.FIXED_READERS[14]):
            begin, code = abi.checked_context()
            with self.subTest(site=hex(abi.site)), self.assertRaisesRegex(ValueError, 'ABI mismatch'):
                self.audit(fixed=changed(self.fixed, begin + len(code) - 1, bytes([code[-1] ^ 1])))

    def test_all_bank_direct_readers_are_verified(self):
        site = c.DIRECT_BANK_READER.site - c.BANK_START
        for selector, data in self.windows.items():
            with self.subTest(selector=selector), self.assertRaisesRegex(ValueError, 'ABI mismatch'):
                self.audit(windows={**self.windows, selector: changed(data, site, b'\x00')})

    def test_unexpected_fixed_and_selector_literals_are_rejected(self):
        for operand in (c.COLLISION_SITE, c.COLLISION_BASE):
            # Odd-aligned match is rejected too: no silent partial census.
            data = operand.to_bytes(4, 'big')
            with self.assertRaisesRegex(ValueError, 'unexpected'):
                self.audit(fixed=changed(self.fixed, 0x101, data))
            with self.assertRaisesRegex(ValueError, 'unexpected'):
                self.audit(selector=changed(self.selector, 0x200, data))

    def test_unexpected_bank_literals_rejected(self):
        for operand in (c.COLLISION_SITE, c.COLLISION_BASE):
            data = operand.to_bytes(4, 'big')
            with self.assertRaisesRegex(ValueError, 'unexpected'):
                self.audit(windows={**self.windows,
                                    4: changed(self.windows[4], 0x3000, data)})

    def test_collision_directory_geometry_not_bypassed(self):
        bank = changed(self.windows[2], c.COLLISION_SITE - c.BANK_START,
                       (c.COLLISION_BASE + 2).to_bytes(4, 'big'))
        with self.assertRaisesRegex(ValueError, 'collision directory'):
            self.audit(windows={**self.windows, 2: bank})

    def test_reject_invalid_program_windows(self):
        for fixed, selector, windows in (
            (self.fixed[:-2], self.selector, self.windows),
            (bytearray(self.fixed), self.selector, self.windows),
            (self.fixed, self.selector[:-2], self.windows),
            (self.fixed, self.selector, {k: v for k, v in self.windows.items() if k != 6}),
        ):
            with self.assertRaises(ValueError):
                self.audit(fixed=fixed, selector=selector, windows=windows)


class SplitRouteTests(unittest.TestCase):
    layout = c.SplitCollisionLayout(0x280000)

    def test_every_native_collision_index_all_readers(self):
        for abi in c.ABIS:
            for index in range(c.NATIVE_COUNT):
                route = c.route_collision(self.layout, abi, index)
                expected = index if abi.mask is None else index & abi.mask
                self.assertEqual(route.effective_index, expected)
                self.assertEqual(route.base, c.COLLISION_BASE)
                self.assertEqual(route.pointer_address, c.COLLISION_BASE + expected * 4)
                self.assertEqual(route.index_word, expected * 4)
                self.assertFalse(route.activation_allowed)
                self.assertTrue(route.base_ccr_preserved)

    def test_all_new_group_indices_or_explicit_refusal(self):
        for abi in c.ABIS:
            for index in range(c.NATIVE_COUNT, c.EXTENSION_END):
                if abi.mask is not None:
                    with self.assertRaisesRegex(ValueError, 'masked'):
                        c.route_collision(self.layout, abi, index, extension=True)
                else:
                    route = c.route_collision(self.layout, abi, index, extension=True)
                    self.assertEqual(route.base, self.layout.biased_base)
                    self.assertEqual(route.index_word, 4 * index)
                    self.assertEqual(route.pointer_address,
                                     self.layout.page_start + 4 * (index - c.NATIVE_COUNT))
                    self.assertFalse(route.activation_allowed)

    def test_packed_flags_never_silently_removed_at_masked_reader(self):
        abi = next(a for a in c.ABIS if a.mask is not None)
        for word in (0x0800, 0x0A00, 0x0FFF, 0x8001, 0xFFFF):
            route = c.route_collision(self.layout, abi, word)
            self.assertEqual(route.effective_index, word & c.MASKED_LIMIT)
            self.assertEqual(route.pointer_address, c.COLLISION_BASE + (word & c.MASKED_LIMIT) * 4)

    def test_prescaled_input_still_selects_original_index(self):
        for abi in (c.FIXED_READERS[1], c.DIRECT_BANK_READER):
            self.assertTrue(abi.pre_scaled)
            route = c.route_collision(self.layout, abi, 0xA7F, extension=True)
            self.assertEqual(route.index_word, 0x29FC)
            self.assertEqual(route.pointer_address, self.layout.page_start + 508)

    def test_unmasked_boundaries_and_wrap_rejected(self):
        abi = c.FIXED_READERS[0]
        for word in (c.NATIVE_COUNT, 0xA80, 0x4000, 0xFFFF, -1, 0x10000, True, 2.0):
            with self.assertRaises(ValueError):
                c.route_collision(self.layout, abi, word)
        for word in (0, c.NATIVE_COUNT - 1, c.EXTENSION_END, 0xFFFF):
            with self.assertRaises(ValueError):
                c.route_collision(self.layout, abi, word, extension=True)

    def test_page_boundary_and_known_overlap_protection(self):
        for address in (c.BANK_START, c.BANK_END - c.PAGE_BYTES + 2,
                        c.COLLISION_BASE, c.COLLISION_POINTER_END - 2,
                        c.DIRECT_BANK_READER.site - 10,
                        self.layout.page_start + 1, True):
            with self.subTest(address=address), self.assertRaises(ValueError):
                c.SplitCollisionLayout(address)
        end = c.SplitCollisionLayout(c.BANK_END - c.PAGE_BYTES)
        self.assertEqual(c.route_collision(end, c.DIRECT_BANK_READER, 0xA7F, extension=True).pointer_address,
                         c.BANK_END - 4)

    def test_unrecognized_abi_and_non_boolean_extension_intent(self):
        for abi, ext in ((replace(c.ABIS[0], site=0x40), False), (c.ABIS[0], 1)):
            with self.assertRaises(ValueError):
                c.route_collision(self.layout, abi, 1, extension=ext)


if __name__ == '__main__':
    unittest.main()

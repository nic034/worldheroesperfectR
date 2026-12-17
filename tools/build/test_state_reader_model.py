"""Synthetic reader ABI tests; no game ROMs, emulator or generated patches."""

import struct
import unittest
from dataclasses import replace

from fighter_contract import NATIVE_STATE_COUNT, EXTENDED_STATE_COUNT, StateRow
from roster_integration_audit import READERS
import state_reader_model as m


# Arbitrary non-overlapping arithmetic fixtures.  These are NOT free-space
# candidates or addresses approved for installation in the real program.
SEPARATE = m.SeparateLayout(0x10000, 0x20000, 0x40000, 0x50000)
COMBINED = m.CombinedLayout(0x60000, 0x70000)
# Intentionally unordered addresses to ensure logical page ordering is used.
FRAGMENTED = m.FragmentedLayout(0x10000, 0x20000, 0x40000, (0x90000, 0x81000, 0x88000))


def registers(abi, index, ccr=0x1F, high=0):
    if abi.entry_units != 1 and high:
        raise ValueError('test helper only adds high words to unscaled D0')
    return m.Registers(
        (high | (index * abi.entry_units), 0x12345678, 0x89ABCDEF, 3, 4, 5, 6, 7),
        (0x220000, 0x330000, 0x440000, 0x550000, 0x660000, 0x770000, 0x880000, 0x10FFF0),
        ccr, abi.site,
    )


def synthetic_classes(count):
    return bytes((7 * i + (i // 384) + 1) & 63 for i in range(count))


def synthetic_pointers(count):
    return b''.join(struct.pack('>I', 0xA0000 + i * 2) for i in range(count))


def synthetic_memory():
    data = bytearray(0x100000)
    classes = synthetic_classes(EXTENDED_STATE_COUNT)
    pointers = synthetic_pointers(EXTENDED_STATE_COUNT)
    for base, content in (
        (SEPARATE.native_class, classes[:NATIVE_STATE_COUNT]),
        (SEPARATE.extension_class, classes[NATIVE_STATE_COUNT:]),
        (SEPARATE.native_script, pointers[:NATIVE_STATE_COUNT * 4]),
        (SEPARATE.extension_script, pointers[NATIVE_STATE_COUNT * 4:]),
        (COMBINED.class_base, classes),
        (COMBINED.script_base, pointers),
    ):
        data[base:base + len(content)] = content
    return bytes(data), classes, pointers


class StateReaderTests(unittest.TestCase):
    def test_exact_eight_reader_sites_match_preflight(self):
        self.assertEqual(len(m.ABIS), len(READERS))
        for abi, (site, table, entry_units, reg, _, suffix) in zip(m.ABIS, READERS):
            with self.subTest(site=hex(site)):
                self.assertEqual((abi.site, abi.table, abi.entry_units, f'A{abi.target}'),
                                 (site, table, entry_units, reg))
                if table == 'class':
                    self.assertTrue(suffix.startswith('d2c0'))  # ADDA.W
                    self.assertEqual(abi.index_mode, 'word_index')
                else:
                    self.assertIn('d1c0', suffix)  # ADDA.L, not .W
                    if entry_units == 4:
                        self.assertEqual(abi.index_mode, 'prescaled_long')
                    elif 'e548d1c0' in suffix:
                        self.assertEqual(abi.index_mode, 'lsl_word')
                    elif 'd080d080d1c0' in suffix:
                        self.assertEqual(abi.index_mode, 'add_long')
                    else:
                        self.fail('unexpected continuation arithmetic')

    def test_exhaustive_effective_addresses_and_synthetic_read_values(self):
        memory, classes, pointers = synthetic_memory()
        for abi in m.ABIS:
            with self.subTest(site=hex(abi.site)):
                stride = abi.stride
                native_base = (SEPARATE.native_class if abi.table == 'class'
                               else SEPARATE.native_script)
                ext_base = (SEPARATE.extension_class if abi.table == 'class'
                            else SEPARATE.extension_script)
                combined_base = (COMBINED.class_base if abi.table == 'class'
                                 else COMBINED.script_base)
                expected = classes if abi.table == 'class' else pointers
                for index in range(EXTENDED_STATE_COUNT):
                    state = registers(abi, index, high=(0xBAAD0000 if abi.table == 'class' else 0))
                    separate = m.evaluate_reader(SEPARATE, state)
                    combined = m.evaluate_reader(COMBINED, state)
                    if index < NATIVE_STATE_COUNT:
                        expected_sep = native_base + index * stride
                    else:
                        expected_sep = ext_base + (index - NATIVE_STATE_COUNT) * stride
                    expected_comb = combined_base + index * stride
                    if (separate.effective_address != expected_sep or
                            combined.effective_address != expected_comb):
                        self.fail(f'wrong state index/address at {abi.site:#x}, {index:#x}')
                    ref = expected[index * stride:(index + 1) * stride]
                    self.assertEqual(memory[expected_sep:expected_sep + stride], ref)
                    self.assertEqual(memory[expected_comb:expected_comb + stride], ref)
                    self.assertEqual(separate.state_index, index)
                    self.assertEqual(combined.state_index, index)

    def test_base_load_preserves_all_other_registers_and_every_ccr_pattern(self):
        boundaries = (0, 1, NATIVE_STATE_COUNT - 1, NATIVE_STATE_COUNT,
                      EXTENDED_STATE_COUNT - 1)
        for abi in m.ABIS:
            for layout in (SEPARATE, FRAGMENTED, COMBINED):
                for index in boundaries:
                    for ccr in range(32):
                        state = registers(abi, index, ccr, high=(0xFFFF0000 if abi.table == 'class' else 0))
                        result = m.evaluate_reader(layout, state)
                        post = result.base_boundary
                        expected_a = list(state.a)
                        expected_a[abi.target] = layout.base(abi, index)
                        self.assertEqual(post.a, tuple(expected_a))
                        self.assertEqual(post.d, state.d)
                        self.assertEqual(post.ccr, ccr)
                        self.assertEqual(post.pc, abi.site + 6)

    def test_native_base_remains_verbatim_and_extension_bias_preserves_d0(self):
        for abi in m.ABIS:
            native = SEPARATE.native_class if abi.table == 'class' else SEPARATE.native_script
            extension = SEPARATE.extension_class if abi.table == 'class' else SEPARATE.extension_script
            before = m.evaluate_reader(SEPARATE, registers(abi, NATIVE_STATE_COUNT - 1))
            after = m.evaluate_reader(SEPARATE, registers(abi, NATIVE_STATE_COUNT))
            self.assertEqual(before.base_boundary.a[abi.target], native)
            self.assertEqual(after.base_boundary.a[abi.target], extension - NATIVE_STATE_COUNT * abi.stride)
            self.assertEqual(after.base_boundary.d[0], abi.threshold)
            self.assertEqual(after.effective_address, extension)

    def test_index_arithmetic_flags_and_prescaled_input(self):
        for abi in m.ABIS:
            for index in (0, 1, NATIVE_STATE_COUNT - 1, NATIVE_STATE_COUNT, EXTENDED_STATE_COUNT - 1):
                for ccr in (0, m.CCR_X | m.CCR_C | m.CCR_N | m.CCR_V, 0x1F):
                    result = m.evaluate_reader(SEPARATE, registers(abi, index, ccr))
                    if abi.index_mode in ('lsl_word', 'add_long'):
                        self.assertEqual(result.address_d0, index * 4)
                        self.assertEqual(result.address_ccr, m.CCR_Z if index == 0 else 0)
                    else:
                        self.assertEqual(result.address_d0, index * abi.entry_units)
                        self.assertEqual(result.address_ccr, ccr)

    def test_class_high_word_ignored_but_preserved(self):
        for abi in m.ABIS[:2]:
            for high in (0, 0x80000000, 0xFFFF0000, 0x12340000):
                state = registers(abi, NATIVE_STATE_COUNT + 1, high=high)
                result = m.evaluate_reader(SEPARATE, state)
                self.assertEqual(result.effective_address, SEPARATE.extension_class + 1)
                self.assertEqual(result.address_d0, high | (NATIVE_STATE_COUNT + 1))

    def test_reject_high_long_bits_at_all_script_sites(self):
        for abi in m.ABIS[2:]:
            state = registers(abi, NATIVE_STATE_COUNT)
            bad = replace(state, d=(state.d[0] | 0x10000,) + state.d[1:])
            with self.subTest(site=hex(abi.site)), self.assertRaisesRegex(ValueError, 'index'):
                m.evaluate_reader(SEPARATE, bad)

    def test_invalid_indices_cannot_alias_a_native_or_extension_row(self):
        for abi in m.ABIS:
            state = registers(abi, 0)
            for value in (abi.upper_bound, abi.upper_bound + 1, 0x8000, 0xFFFFFFFF):
                with self.subTest(site=hex(abi.site), d0=hex(value)):
                    with self.assertRaisesRegex(ValueError, 'index'):
                        m.evaluate_reader(SEPARATE, replace(state, d=(value,) + state.d[1:]))
            if abi.entry_units == 4:
                for index in (0, NATIVE_STATE_COUNT - 1, NATIVE_STATE_COUNT, EXTENDED_STATE_COUNT - 1):
                    for remainder in (1, 2, 3):
                        value = index * 4 + remainder
                        with self.assertRaisesRegex(ValueError, 'misaligned'):
                            m.evaluate_reader(SEPARATE, replace(state, d=(value,) + state.d[1:]))

    def test_layout_shape_validation_is_not_allocation_proof(self):
        bad = (
            (0x10001, 0x20000, 0x40000, 0x50000),
            (0x10000, 0x10020, 0x40000, 0x50000),
            (0x10000, 0x20000, 0x10000, 0x50000),
            (0x10000, 0x20000, 0x40000, 0xFFF00),
            (0x10000, 0x20000, 0x200, 0x50000),
        )
        for args in bad:
            with self.subTest(args=args), self.assertRaises(ValueError):
                m.SeparateLayout(*args)
        with self.assertRaisesRegex(ValueError, 'overlapping'):
            m.CombinedLayout(0x60000, 0x60100)
        with self.assertRaises(ValueError):
            m.CombinedLayout(0x60000, 0x200000)

    def test_unknown_pc_invalid_registers_and_unverified_layout_rejected(self):
        state = registers(m.ABIS[0], 0)
        with self.assertRaisesRegex(ValueError, 'reader PC'):
            m.evaluate_reader(SEPARATE, replace(state, pc=state.pc + 2))
        with self.assertRaisesRegex(ValueError, 'layout'):
            m.evaluate_reader(None, state)
        for fields in ({'ccr': 0x20}, {'d': ()}, {'pc': 1}, {'a': (-1,) + state.a[1:]}):
            with self.assertRaises(ValueError):
                replace(state, **fields)

    def test_fragmented_pages_cover_every_script_index_without_aliases(self):
        memory, classes, pointers = synthetic_memory()
        data = bytearray(memory)
        row = StateRow(classes[NATIVE_STATE_COUNT:],
                       struct.unpack('>384I', pointers[NATIVE_STATE_COUNT * 4:]))
        payloads = FRAGMENTED.encode_state_row(row)
        for base, content in payloads.items():
            data[base:base + len(content)] = content
        for abi in m.ABIS:
            with self.subTest(site=hex(abi.site)):
                addresses = set()
                for index in range(EXTENDED_STATE_COUNT):
                    result = m.evaluate_reader(FRAGMENTED, registers(abi, index))
                    if index < NATIVE_STATE_COUNT:
                        if abi.table == 'class':
                            expected = FRAGMENTED.native_class + index
                        else:
                            expected = FRAGMENTED.native_script + index * 4
                    elif abi.table == 'class':
                        expected = FRAGMENTED.extension_class + index - NATIVE_STATE_COUNT
                    else:
                        page, relative = divmod(index - NATIVE_STATE_COUNT, 128)
                        expected = FRAGMENTED.script_pages[page] + relative * 4
                        self.assertEqual(FRAGMENTED.script_page(index), (page, relative))
                    self.assertEqual(result.effective_address, expected)
                    addresses.add(result.effective_address)
                    reference = (classes[index:index + 1] if abi.table == 'class'
                                 else pointers[index * 4:(index + 1) * 4])
                    self.assertEqual(data[expected:expected + abi.stride], reference)
                self.assertEqual(len(addresses), EXTENDED_STATE_COUNT)

    def test_fragmented_layout_boundary_and_allocation_shape(self):
        for page in range(3):
            first = NATIVE_STATE_COUNT + page * 128
            self.assertEqual(FRAGMENTED.script_page(first), (page, 0))
            self.assertEqual(FRAGMENTED.script_page(first + 127), (page, 127))
        for index in (0, NATIVE_STATE_COUNT - 1, EXTENDED_STATE_COUNT, -1):
            with self.assertRaises(ValueError):
                FRAGMENTED.script_page(index)
        smaller = m.FragmentedLayout(0x10000, 0x20000, 0x40000,
                                     tuple(0x80000 + k * 0x200 for k in range(6)), 64)
        self.assertEqual(smaller.script_page(EXTENDED_STATE_COUNT - 1), (5, 63))
        for abi in m.ABIS[2:]:
            for index in (NATIVE_STATE_COUNT, NATIVE_STATE_COUNT + 64, EXTENDED_STATE_COUNT - 1):
                page, relative = smaller.script_page(index)
                result = m.evaluate_reader(smaller, registers(abi, index))
                self.assertEqual(result.effective_address, smaller.script_pages[page] + relative * 4)
        for options in (
                {'script_pages': (0x90000, 0x81000)},
                {'script_pages': (0x90000, 0x90000, 0x88000)},
                {'script_pages': (0x90000, 0x90100, 0x88000)},
                {'script_pages': (0x90000, 0x40000, 0x88000)},
                {'script_pages': (0x90000, 0x10000, 0x88000)},
                {'script_pages': (0x90000, 0x20000, 0x88000)},
                {'script_pages': (0x90000, 0x81001, 0x88000)},
                {'script_pages': (0x90000, 0xFFF00, 0x88000)},
                {'script_pages': (0x90000, 0x0800, 0x88000)},
                {'page_entries': 0}, {'page_entries': 127}, {'page_entries': 256}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                replace(FRAGMENTED, **options)

    def test_fragmented_payload_roundtrip_uses_page_order_and_rejects_bad_shape(self):
        row = StateRow(synthetic_classes(384), tuple(0x92000 + i * 2 for i in range(384)))
        payloads = FRAGMENTED.encode_state_row(row)
        self.assertEqual(set(payloads), {FRAGMENTED.extension_class, *FRAGMENTED.script_pages})
        self.assertEqual(tuple(len(payloads[base]) for base in FRAGMENTED.script_pages), (512, 512, 512))
        self.assertEqual(len(payloads[FRAGMENTED.extension_class]), 384)
        self.assertEqual(FRAGMENTED.reconstruct_state_row(dict(reversed(tuple(payloads.items())))), row)
        missing = dict(payloads)
        del missing[FRAGMENTED.script_pages[-1]]
        with self.assertRaisesRegex(ValueError, 'missing or extra'):
            FRAGMENTED.reconstruct_state_row(missing)
        with self.assertRaisesRegex(ValueError, 'missing or extra'):
            FRAGMENTED.reconstruct_state_row({**payloads, 0xFFFF0: b''})
        page = FRAGMENTED.script_pages[0]
        for bad in (payloads[page][:-4], bytearray(payloads[page])):
            with self.assertRaisesRegex(ValueError, 'shape'):
                FRAGMENTED.reconstruct_state_row({**payloads, page: bad})
        with self.assertRaisesRegex(ValueError, 'pointer'):
            FRAGMENTED.reconstruct_state_row({**payloads, page: bytes(512)})
        with self.assertRaisesRegex(ValueError, 'expected validated StateRow'):
            FRAGMENTED.encode_state_row(b'')

    def test_model_does_not_authorize_activation_or_claim_timing(self):
        result = m.qualification_boundary()
        self.assertTrue(result['combined_layout_original_instruction_forms_possible'])
        self.assertTrue(result['separate_layout_native_base_unchanged'])
        for key in ('separate_layout_native_timing_neutral', 'combined_layout_ownership_proven',
                    'fragmented_layout_native_timing_neutral', 'fragmented_layout_ownership_proven',
                    'actual_helper_executed', 'mame_timing_validated', 'activation_allowed'):
            self.assertIs(result[key], False)


if __name__ == '__main__':
    unittest.main()

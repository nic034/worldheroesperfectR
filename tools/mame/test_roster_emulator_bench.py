"""ROM-free tests of the original MAME reader diagnostic harness."""
import unittest
from dataclasses import replace

import roster_emulator_bench as b


class FixtureTests(unittest.TestCase):
    def test_records_include_full_rows_all_ccr_boundaries_and_continuation_sr(self):
        for abi in b.FAMILIES:
            raw, count = b.records(abi)
            self.assertEqual(count, b.EXTENDED_STATE_COUNT + len(b.BOUNDARIES) * 32)
            self.assertEqual(len(raw), count * b.RECORD.size)
            rows = list(b.RECORD.iter_unpack(raw))
            for i in (0, b.NATIVE_STATE_COUNT-1, b.NATIVE_STATE_COUNT, b.EXTENDED_STATE_COUNT-1):
                d0, base, effective, value, sr, continuation_sr = rows[i]
                self.assertEqual(abi.state_index(d0), i)
                self.assertEqual(base + i * abi.stride, effective)
                self.assertEqual(value, b.payload(abi, i))
                self.assertEqual(sr, 0x2700 | i & 31)
                expected = b.evaluate_reader(b.LAYOUT, b.fixture(abi, i, i & 31))
                self.assertEqual(continuation_sr, 0x2700 | expected.address_ccr)
            for start in range(b.EXTENDED_STATE_COUNT, count, 32):
                self.assertEqual([row[4] for row in rows[start:start+32]], list(range(0x2700, 0x2720)))

    def test_synthetic_table_data_and_negative_control(self):
        a, c = bytearray(b._program()), bytearray(b._program())
        offsets = b.build_tables(a)
        neg = b.build_tables(c, negative=True)
        self.assertEqual(offsets, neg)
        self.assertEqual(offsets['lsl_word'], offsets['add_long'])
        first = offsets['word_index'][0]
        baseline, broken = b.RECORD.unpack_from(a, first), b.RECORD.unpack_from(c, first)
        self.assertEqual(broken[1], baseline[1]+2)
        self.assertEqual(baseline[:1]+baseline[2:], broken[:1]+broken[2:])
        for abi in b.FAMILIES[:2]:
            for i in (0, b.NATIVE_STATE_COUNT-1, b.NATIVE_STATE_COUNT, b.EXTENDED_STATE_COUNT-1):
                address = b.LAYOUT.base(abi,i)+i*abi.stride
                self.assertEqual(int.from_bytes(a[address:address+abi.stride], 'big'), b.payload(abi,i))

    def test_guard_diagnostic_cases_target_real_illegal_word(self):
        from state_reader_probe import execute
        probe = b.build_probe(b.LAYOUT, b.POINTER, extension_only=True)
        cases = b.guard_cases(probe)
        self.assertEqual(len(cases), b.GROUP_COUNT)
        for abi, d0, entry, illegal_pc in cases:
            regs = b.fixture(abi, 0, 0x1F)
            regs = replace(regs, d=(d0, *regs.d[1:]))
            trace = execute(probe, regs, origin=b.EXTENSION_ONLY)
            self.assertTrue(trace.trapped)
            self.assertEqual(trace.boundary.pc-2, illegal_pc)
            offset = illegal_pc - b.EXTENSION_ONLY
            self.assertEqual(probe.code[offset:offset+2], b'\x4a\xfc')
            self.assertGreaterEqual(entry, b.EXTENSION_ONLY)

    def test_group_manifest_and_assembly_no_helper_in_native_direct_route(self):
        p = bytearray(b._program())
        offsets = b.build_tables(p)
        group_list = b.groups(offsets, b.build_probe(b.LAYOUT,b.POINTER),
                              b.build_probe(b.LAYOUT,b.POINTER,compact=False),
                              b.build_probe(b.LAYOUT,b.POINTER,extension_only=True))
        self.assertEqual(len(group_list), b.GROUP_COUNT)
        self.assertEqual(sum(g[3] for g in group_list), 94976)
        for _, _, _, _, instruction in group_list[:8]: self.assertTrue(instruction.startswith('jsr '))
        for _, _, _, count, instruction in group_list[8:12]:
            self.assertEqual(count, b.NATIVE_STATE_COUNT)
            self.assertNotIn('jsr', instruction)
        src = b.assembly(group_list)
        self.assertIn('group_16_enter:', src)
        self.assertIn('group_16_leave:', src)
        self.assertIn('fail_continuation_sr:', src)


class QualificationTests(unittest.TestCase):
    def setUp(self):
        counts = [7936] * 8 + [7296] * 4 + [576]*4
        self.manifest = {'negative_control': False, 'expected_cases': sum(counts),
                         'groups': [{'cases': n} for n in counts]}
        self.result = {'magic': b.PASS, 'group': b.GROUP_COUNT, 'failure': 0,
                       'completed': sum(counts), 'group_counts': counts}

    def test_exact_counts_required(self):
        b.qualify_result(self.manifest, self.result)
        for mutation in ({'completed': 0}, {'group': 15}, {'failure': 1},
                         {'magic': b.FAIL}, {'group_counts': [0]*16}):
            with self.assertRaises(ValueError):
                b.qualify_result(self.manifest, dict(self.result, **mutation))

    def test_negative_control_requires_exact_failure(self):
        manifest = dict(self.manifest, negative_control=True)
        negative = {'magic': b.FAIL, 'group': 1, 'failure': 21, 'completed': 0, 'group_counts': [0]*16}
        b.qualify_result(manifest, negative)
        for mutation in ({'magic': b.PASS}, {'failure': 30}, {'completed': 1}, {'group': 2}):
            with self.assertRaises(ValueError):
                b.qualify_result(manifest, dict(negative, **mutation))


if __name__ == '__main__':
    unittest.main()

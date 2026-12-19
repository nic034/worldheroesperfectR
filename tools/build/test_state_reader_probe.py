"""Test actual original helper machine words in an isolated decoder."""
from dataclasses import replace
import hashlib
import unittest

from state_reader_model import ABIS, FragmentedLayout, evaluate_reader
from fighter_contract import NATIVE_STATE_COUNT, EXTENDED_STATE_COUNT
from state_reader_probe import LAYOUT, BASELINE, build_probe, execute, fixture, qualify


class HelperProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.probe = build_probe()
        cls.reference = build_probe(compact=False)

    def test_exact_native_and_extension_boundaries_for_all_indices(self):
        report = qualify()
        self.assertEqual(report['valid_index_reader_combinations'], 61440)
        self.assertEqual(report['identical_reference_traces'], 61440)
        self.assertEqual(report['nominal_cycle_delta_vs_reference'], 0)
        self.assertEqual(report['helper_bytes_saved'], 20)
        self.assertFalse(report['native_timing_neutral'])
        self.assertFalse(report['activation_allowed'])
        self.assertFalse(report['rom_written'])
        self.assertFalse(report['mame_run'])

    def test_all_ccr_patterns_and_all_page_boundaries(self):
        indices = (0, NATIVE_STATE_COUNT - 1, NATIVE_STATE_COUNT,
                   NATIVE_STATE_COUNT + 127, NATIVE_STATE_COUNT + 128,
                   NATIVE_STATE_COUNT + 255, NATIVE_STATE_COUNT + 256,
                   EXTENDED_STATE_COUNT - 1)
        for abi in ABIS:
            for index in indices:
                for ccr in range(32):
                    regs = fixture(abi, index, ccr)
                    t = execute(self.probe, regs, sr_high=0x2700)
                    self.assertFalse(t.trapped)
                    self.assertEqual(t, execute(self.reference, regs, sr_high=0x2700))
                    self.assertEqual(t.boundary, evaluate_reader(LAYOUT, regs).base_boundary)
                    self.assertEqual(t.sr, 0x2700 | ccr)
                    self.assertEqual(t.stack_bytes, 6)

    def test_reference_bytes_and_compact_size(self):
        # The original evidence is immutable; the reference must remain exact.
        self.assertEqual(hashlib.sha256(self.reference.code).hexdigest(),
                         '2efe228caa4013f2c50c7a992c75af8baaad5b09e132f841325a41c1ba254637')
        self.assertEqual(len(self.reference.code), 186)
        self.assertEqual(len(self.probe.code), 166)
        self.assertEqual(self.probe.labels['.Lscript_shared_page0'] + 8,
                         self.probe.labels['.Lscript_shared_page1'])
        self.assertEqual(self.probe.labels['.Lscript_shared_page1'] + 8,
                         self.probe.labels['.Lscript_shared_invalid'])

    def test_relocated_synthetic_layout(self):
        layout = FragmentedLayout(0x18000, 0x30000, 0x45000,
                                  (0x92000, 0x94000, 0x91000))
        probe = build_probe(layout, 0xA0100)
        reference = build_probe(layout, 0xA0100, compact=False)
        for abi in ABIS:
            for index in (0, NATIVE_STATE_COUNT - 1, NATIVE_STATE_COUNT,
                          NATIVE_STATE_COUNT + 127, NATIVE_STATE_COUNT + 128,
                          NATIVE_STATE_COUNT + 255, NATIVE_STATE_COUNT + 256,
                          EXTENDED_STATE_COUNT - 1):
                regs = fixture(abi, index, 31)
                trace = execute(probe, regs, origin=0xC0000)
                self.assertEqual(trace, execute(reference, regs, origin=0xC0000))
                self.assertEqual(trace.boundary, evaluate_reader(layout, regs).base_boundary)

    def assert_same_diagnostic_trap(self, regs):
        compact = execute(self.probe, regs)
        reference = execute(self.reference, regs)
        self.assertTrue(compact.trapped)
        # Trap PC naturally differs because helper offsets changed. All other
        # observable state and nominal pre-trap costs must match.
        self.assertEqual(replace(compact, boundary=replace(compact.boundary, pc=0)),
                         replace(reference, boundary=replace(reference.boundary, pc=0)))
        return compact

    def test_extension_only_helper_valid_range_and_no_extra_native_path(self):
        probe = build_probe(extension_only=True)
        self.assertLess(len(probe.code), len(self.probe.code))
        for abi in ABIS:
            for index in range(NATIVE_STATE_COUNT, EXTENDED_STATE_COUNT):
                regs = fixture(abi, index, 31 & index)
                original = execute(self.probe, regs)
                new = execute(probe, regs)
                self.assertEqual(new, replace(original, clocks=original.clocks - 2))
            for index in (0, 1, NATIVE_STATE_COUNT - 1, EXTENDED_STATE_COUNT):
                self.assertTrue(execute(probe, fixture(abi, index, 31)).trapped)
        with self.assertRaises(ValueError):
            build_probe(compact=False, extension_only=True)
        from m68k_llvm import AssemblerError, assemble
        required = ('probe_class', 'probe_script', 'probe_scaled')
        try:
            independent = assemble(probe.assembly, required_symbols=required)
        except AssemblerError as exc:
            if 'optional libLLVM 19 with M68k backend unavailable' in str(exc):
                self.skipTest(str(exc))
            raise
        self.assertEqual(independent.code, probe.code)
        self.assertEqual(independent.symbols, {name: probe.labels[name] for name in required})

    def test_native_cycle_cost_refuses_neutrality(self):
        for abi in ABIS:
            result = execute(self.probe, fixture(abi, 1, 0))
            self.assertEqual(result.clocks - BASELINE[abi.table],
                             70 if abi.table == 'class' else 76)
            self.assertEqual(result.instructions, 6)

    def test_out_of_range_indices_trap_in_diagnostic(self):
        for abi in ABIS:
            for index in (EXTENDED_STATE_COUNT, EXTENDED_STATE_COUNT + 1):
                regs = fixture(abi, index, 0x1F)
                t = self.assert_same_diagnostic_trap(regs)
                self.assertEqual(t.boundary.ccr, regs.ccr)
                self.assertEqual(t.boundary.a[7], regs.a[7] - 4)

    def test_dirty_script_high_word_and_misaligned_extension_trap(self):
        for abi in ABIS:
            if abi.table != 'script':
                continue
            regs = fixture(abi, 0, 0)
            dirty = replace(regs, d=(0x10000, *regs.d[1:]))
            self.assert_same_diagnostic_trap(dirty)
            if abi.entry_units == 4:
                for index in range(NATIVE_STATE_COUNT, EXTENDED_STATE_COUNT):
                    for offset in (1, 2, 3):
                        valid = fixture(abi, index, index & 31)
                        misaligned = replace(valid, d=(valid.d[0] + offset, *valid.d[1:]))
                        self.assert_same_diagnostic_trap(misaligned)

    def test_invalid_emitted_instruction_detected(self):
        broken = replace(self.probe, code=b'\xff\xff' + self.probe.code[2:])
        with self.assertRaisesRegex(ValueError, 'Unsupported instruction'):
            execute(broken, fixture(ABIS[0], 1, 0))

    def test_emitter_no_relocation_and_llvm_byte_comparison_when_present(self):
        from m68k_llvm import AssemblerError, assemble
        required = ('probe_class', 'probe_script', 'probe_scaled')
        try:
            independent = assemble(self.probe.assembly, required_symbols=required)
        except AssemblerError as exc:
            if "optional libLLVM 19 with M68k backend unavailable" in str(exc):
                self.skipTest(str(exc))
            raise
        self.assertEqual(independent.code, self.probe.code)
        self.assertEqual({name: independent.symbols[name] for name in required},
                         {name: self.probe.labels[name] for name in required})
        reference = assemble(self.reference.assembly, required_symbols=required)
        self.assertEqual(reference.code, self.reference.code)
        self.assertEqual({name: reference.symbols[name] for name in required},
                         {name: self.reference.labels[name] for name in required})


if __name__ == '__main__':
    unittest.main()

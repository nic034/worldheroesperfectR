"""Test actual original helper machine words in an isolated decoder."""
from dataclasses import replace
import unittest

from state_reader_model import ABIS, evaluate_reader
from fighter_contract import NATIVE_STATE_COUNT, EXTENDED_STATE_COUNT
from state_reader_probe import LAYOUT, BASELINE, build_probe, execute, fixture, qualify


class HelperProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.probe = build_probe()

    def test_exact_native_and_extension_boundaries_for_all_indices(self):
        report = qualify()
        self.assertEqual(report['valid_index_reader_combinations'], 61440)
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
                    self.assertEqual(t.boundary, evaluate_reader(LAYOUT, regs).base_boundary)
                    self.assertEqual(t.sr, 0x2700 | ccr)
                    self.assertEqual(t.stack_bytes, 6)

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
                t = execute(self.probe, regs)
                self.assertTrue(t.trapped)
                self.assertEqual(t.boundary.ccr, regs.ccr)
                self.assertEqual(t.boundary.a[7], regs.a[7] - 4)

    def test_dirty_script_high_word_and_misaligned_extension_trap(self):
        for abi in ABIS:
            if abi.table != 'script':
                continue
            regs = fixture(abi, 0, 0)
            dirty = replace(regs, d=(0x10000, *regs.d[1:]))
            self.assertTrue(execute(self.probe, dirty).trapped)
            if abi.entry_units == 4:
                for offset in (1, 2, 3):
                    valid = fixture(abi, NATIVE_STATE_COUNT, 0)
                    misaligned = replace(valid, d=(valid.d[0] + offset, *valid.d[1:]))
                    self.assertTrue(execute(self.probe, misaligned).trapped)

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


if __name__ == '__main__':
    unittest.main()

#!/usr/bin/env python3
"""Tests for optional original-code assembler backend (no game ROM required)."""
import unittest

from m68k_llvm import AssemblerError, assemble, parse_elf


class ElfValidationTests(unittest.TestCase):
    def test_invalid_elf(self):
        for data in (b"", b"\x7fELF", b"\x7fELF\1\1\1" + b"\0" * 60,
                     b"\x7fELF\1\2\1" + b"\0" * 60):
            with self.subTest(data=data), self.assertRaises(AssemblerError):
                parse_elf(data)


class LLVMAssemblerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            assemble(".text\nrts\n")
        except AssemblerError as exc:
            if "optional libLLVM 19 with M68k backend unavailable" in str(exc):
                raise unittest.SkipTest(str(exc))
            raise

    def test_verified_helper_instructions(self):
        result = assemble("""
.text
.globl helper
helper:
    .short 0x40e7
    cmpi.w #0xa00,%d0
    bcc .Lalt
    move.w (%sp)+,%ccr
    lea 0x000abcde,%a0
    move.l 0x123460,%a0
    cmpi.l #0x010000,%d0
    bcs .Lend
    bra .Lend
.Lalt:
    move.w (%sp)+,%ccr
.Lend:
    illegal
    rts
""", required_symbols=("helper",))
        self.assertEqual(result.symbols["helper"], 0)
        self.assertEqual(result.code.hex(),
            "40e70c400a00641844df41f9000abcde207900123460"
            "0c80000100006504600244df4afc4e75")

    def test_bit_check_and_rtr_literal(self):
        result = assemble("""
.text
.globl helper
.globl after
helper:
    btst #0,%d0
    bne .Lodd
    bra .Lrestore
.Lodd:
    illegal
.Lrestore:
    .short 0x4e77
after:
    rts
""", required_symbols=("helper", "after"))
        self.assertEqual(result.code.hex(), "08000000660260024afc4e774e75")
        self.assertEqual(result.symbols, {"helper": 0, "after": 12})

    def test_reject_relocation(self):
        with self.assertRaisesRegex(AssemblerError, "relocation"):
            assemble(".text\njsr missing_label\n")

    def test_reject_additional_allocated_section(self):
        with self.assertRaisesRegex(AssemblerError, "another allocated section"):
            assemble(".text\nrts\n.data\n.short 0x1234\n")

    def test_missing_symbol(self):
        with self.assertRaisesRegex(AssemblerError, "missing .text symbol"):
            assemble(".text\nrts\n", required_symbols=("missing",))

    def test_invalid_source_survives_worker_error(self):
        with self.assertRaisesRegex(AssemblerError, "LLVM assembler failed"):
            assemble(".text\nnot_a_68000_instruction\n")
        self.assertEqual(assemble(".text\nrts\n").code, b"\x4e\x75")


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""ROM-free regression guards for the residual arena reproducer."""
import unittest
import hashlib
import residual_arena_raster as r


class ResidualArenaGuards(unittest.TestCase):
    def test_exact_delta(self):
        cpu = bytearray(r.P2_SIZE)
        for start,old,new in r.EDITS:
            cpu[start:start+len(old)] = old
        expected = set(i for start,old,new in r.EDITS for i in range(start,start+len(old)))
        result = r.apply_edits(cpu)
        self.assertEqual(len(expected), r.CHANGED_BYTES)
        self.assertEqual({i for i,(x,y) in enumerate(zip(cpu,result)) if x!=y}, expected)
        for start,old,new in r.EDITS:
            self.assertEqual(result[start:start+len(new)], new)
        start,old,new = r.EDITS[0]
        cpu[start] ^= 1
        with self.assertRaises(ValueError):
            r.apply_edits(cpu)

    def test_out_of_bank(self):
        cpu = bytes(r.P2_SIZE)
        for start in (0x2fffff, 0x500000, 0x3fffff):
            with self.assertRaises(ValueError):
                r.apply_edits(cpu, [(start, b'\0\0', b'\x01\x01')])

    def test_size_overlap_identity(self):
        with self.assertRaises(ValueError):
            r.apply_edits(b'')
        cpu = bytes(r.P2_SIZE)
        with self.assertRaises(ValueError):
            r.apply_edits(cpu, [(0x300000,b'\0',b'\x01'), (0x300000,b'\0',b'\x02')])
        with self.assertRaises(ValueError):
            r.apply_edits(cpu, [(0x300000,b'\0',b'\0')])

    def test_linked_payload(self):
        cpu = b'\x00' + b'\x12\x34' + b'\x00'
        spec = (1, 2, hashlib.sha256(cpu[1:3]).hexdigest())
        r.verify_payload(cpu, spec, cpu[1:3])
        r.verify_payload(cpu, spec, None)
        with self.assertRaises(ValueError):
            r.verify_payload(cpu, spec, cpu[0:2])
        with self.assertRaises(ValueError):
            r.verify_payload(cpu, (0,*spec[1:]), None)

    def test_wrong_rom_and_wordswap(self):
        with self.assertRaises(ValueError):
            r.correct(bytes(0x200000),bytes(r.P2_SIZE))
        with self.assertRaises(ValueError):
            r.word_swap(b'a')
        self.assertEqual(r.word_swap(b'\x12\x34\x56\x78'),b'\x34\x12\x78\x56')


if __name__ == '__main__':
    unittest.main()

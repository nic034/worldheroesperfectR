import unittest
from dataclasses import replace
from fighter_contract import StateRow
from roster_state_compaction import (
    PackedRow, encode, synthetic_row, decoder_assembly, budget, fixed_screen_capacities
)


class CompactionTest(unittest.TestCase):
    def test_roundtrip_every_dictionary_size(self):
        for n in range(1,257):
            row=synthetic_row(n)
            compact=encode(row)
            self.assertEqual(len(compact.entries),n)
            self.assertEqual(compact.decode(),row)
            self.assertEqual(len(compact.indices),192 if n<=16 else 384)
            self.assertEqual(b''.join(compact.index_pages()),compact.indices)
            self.assertEqual(sum(map(len,compact.pages(48))),4*n)

    def test_257_and_full_distinct_reject(self):
        for n in (257,384):
            with self.assertRaises(ValueError):encode(synthetic_row(n))

    def test_joint_identity_not_pointer_only(self):
        row=StateRow([i%2 for i in range(384)],[0x45678]*384)
        compact=encode(row)
        self.assertEqual(len(compact.entries),2)
        self.assertEqual(compact.decode(),row)

    def test_high_bits_and_invalid_pointer_rejected(self):
        p=encode(synthetic_row(1))
        for bad in (0x08000103,0x00000003,0x22000043,0x10000003,0x30000003):
            with self.assertRaises(ValueError):replace(p,entries=(bad,))

    def test_invalid_indices_and_noncanonical(self):
        p=encode(synthetic_row(17))
        with self.assertRaises(ValueError):replace(p,indices=b'\xff'+p.indices[1:])
        with self.assertRaises(ValueError):replace(p,indices=b'\0'*384)
        with self.assertRaises(ValueError):replace(p,entries=(p.entries[0],)*17)
        with self.assertRaises(ValueError):replace(p,nibble=True)
        with self.assertRaises(ValueError):replace(p,indices=p.indices[:-1])
        with self.assertRaises(ValueError):p.pages(61)

    def test_geometry_and_exact_budget(self):
        p=encode(synthetic_row(128))
        self.assertEqual(fixed_screen_capacities(),(246,246,216,216,214,210))
        x=budget(p,60,124)
        self.assertEqual(x['total_bytes'],1020)
        self.assertTrue(x['geometric_fit_reported_subset'])
        self.assertEqual(x['owned_bytes'],0)
        self.assertFalse(x['activation_allowed'])
        self.assertFalse(budget(encode(synthetic_row(256)),60,164)['geometric_fit_reported_subset'])

    def test_decoder_geometry_rejects_bad_bases(self):
        for ix,db in [((0x90000,), (0x90010,)), ((0x90001,), (0x91000,)),
                      ((0x100000,), (0x91000,)), ((0x90000,), ()),
                      ((0x90000,0x91000), (0x92000,))]:
            with self.assertRaises(ValueError):decoder_assembly(16,True,60,ix,db)

    def test_boundary_and_preservation_in_source(self):
        s=decoder_assembly(64,False,60,(0x90000,0x90200),(0x90400,0x90500))
        self.assertIn('cmpi.w #384,%d1',s)
        self.assertIn('cmpi.w #64,%d1',s)
        self.assertIn('move.w %sr,-(%sp)',s)
        self.assertIn('move.w (%sp)+,%sr',s)
        self.assertIn('suba.l %a0,%a0',s)


if __name__=='__main__':unittest.main()

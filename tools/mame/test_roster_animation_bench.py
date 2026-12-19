import unittest
from roster_animation_bench import fixture,cases,record,qualify,runner,RECORD,HELPER,capacity_screen
from roster_animation_codec import encode,assembly
from roster_emulator_bench import PASS,FAIL

class BenchTests(unittest.TestCase):
    def test_trace_counts_and_negative_guards(self):
        a=fixture()
        valid,invalid,chain=cases(a)
        self.assertEqual(len(valid),2433)
        self.assertEqual(len(invalid),9)
        self.assertEqual(len(chain),95)
        self.assertTrue(all(RECORD.unpack(r)[-1]==1 for r in valid+chain))
        self.assertTrue(all(RECORD.unpack(r)[-1]==0 for r in invalid))
        for before,after in zip(chain,chain[1:]):
            self.assertEqual(RECORD.unpack(before)[4:7],RECORD.unpack(after)[:3])

    def test_compare_storage_variants(self):
        a=fixture()
        p=encode(a,indexed=True);q=encode(a,indexed=False)
        self.assertEqual(p.roundtrip(),q.roundtrip())
        self.assertEqual((p.size,q.size),(422,528))

    def test_assembly_allows_one_bank_only(self):
        p=encode(fixture(),indexed=True)
        self.assertIn('0x290000',assembly(p,0x290000,0x291000,0x292000,0x294000))
        with self.assertRaises(ValueError):assembly(p,0x90000,0x291000,0x292000,0x294000)

    def test_runner_bank_guard_and_carried_cursor(self):
        source=runner([(0x10000,20,False,6),(0x20000,12,True,6)],HELPER+0x200000)
        self.assertIn('move.w #6,0x2ffff0',source)
        self.assertIn('cmpi.w #0xb007,0x201000',source)
        self.assertIn('jsr 0x2a0000',source)
        self.assertIn('group_2:\ncmp.w (%a6),%d0',source)

    def test_fixed_fails_and_bank_candidates_fit(self):
        p=capacity_screen(dict(directory_bytes=116,command_bytes=116,timeline_bytes=74,
                               dictionary_bytes=116,vm_bytes=210))
        self.assertEqual(p["fixed_previous_plus_vm_bytes"],1790)
        self.assertFalse(p["fixed_combined_geometric_fit"])
        self.assertEqual(p["bank_previous_plus_vm_bytes_per_window"],3512)
        self.assertTrue(p["bank_combined_geometric_fit"])
        self.assertEqual(p["confirmed_owned_bytes"],0)

    def test_qualify_fail_closed(self):
        m={'case_counts':[10,5,3],'negative':False}
        r={'magic':PASS,'failure':0,'group':3,'completed':18,'group_counts':[10,5,3]+[0]*13}
        qualify(m,r)
        with self.assertRaises(ValueError):qualify(m,dict(r,completed=17))
        with self.assertRaises(ValueError):qualify(m,dict(r,failure=1))
        m['negative']=True
        qualify(m,{'magic':FAIL,'failure':3,'group':1,'completed':0,'group_counts':[0]*16})
        with self.assertRaises(ValueError):qualify(m,r)

if __name__=='__main__':unittest.main()

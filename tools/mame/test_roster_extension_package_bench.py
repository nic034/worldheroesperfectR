import unittest
from roster_extension_package_bench import (row_data, script_marker, collision_marker,
    attack_word, qualify, runner, PLACEMENT)
from roster_extension_package import state_gate_assembly, collision_gate_assembly
from roster_emulator_bench import PASS, FAIL
from attack_contract import DIRECTORIES
from fighter_contract import COMBAT_WINDOWS


class FixtureTests(unittest.TestCase):
    def groups(self):
        return [{'selector':s,'state_records':0x10000,'collision_records':0x11000,
                 'collision_page':0x260000,'attacks':[(0x270000+i*0x200,0x12000,d.row_size//2)
                 for i,d in enumerate(DIRECTORIES)],'cases':1650} for s in COMBAT_WINDOWS]

    def test_group_geometry_and_native_guard(self):
        row=row_data()
        self.assertEqual(len(row.pointers),384)
        self.assertEqual(len(set(zip(row.classes,row.pointers))),128)
        self.assertEqual(len(set(row.pointers)),32)
        self.assertNotEqual(script_marker(0,0x250004),script_marker(6,0x250004))
        self.assertNotEqual(collision_marker(0,0x260800),collision_marker(6,0x260800))
        self.assertNotEqual(attack_word(0,1,1),attack_word(6,1,1))
        src=runner(self.groups())
        self.assertIn(f'jsr 0x{PLACEMENT.state_gate_origin:x}',src)
        self.assertIn(f'jsr 0x{PLACEMENT.collision_gate_origin:x}',src)
        self.assertIn('move.l #2448,%d0',src)
        self.assertIn('cmpi.w #0x270a,%d5',src)

    def test_exact_results_and_wrong_ids(self):
        for mode,failed,n in [('positive',0,9900),('wrong_bank',1,0),
                              ('bad_script',3,2),('bad_collision',4,392)]:
            good=mode=='positive'
            counts=[1650]*6+[0]*10 if good else [n]+[0]*15
            manifest={'mode':mode,'groups':self.groups()}
            result={'magic':PASS if good else FAIL,'failure':failed,'group':6 if good else 1,
                    'completed':n,'group_counts':counts}
            qualify(manifest,result)
            for key,val in [('completed',n+1),('failure',99),('group',7)]:
                with self.assertRaises(ValueError):qualify(manifest,dict(result,**{key:val}))

    def test_separate_gate_source(self):
        g=state_gate_assembly(PLACEMENT.decoder_origin)
        self.assertIn('cmpi.w #20,%d3',g)
        self.assertIn('jmp 0xa0000',g)
        c=collision_gate_assembly(0x260000)
        self.assertIn('cmpi.w #2560,%d0',c)
        self.assertIn('cmpi.w #2688,%d0',c)
        self.assertIn('move.l (%sp)+,%d0',c)
        with self.assertRaises(ValueError):collision_gate_assembly(0x2ffffe)


if __name__=='__main__':unittest.main()

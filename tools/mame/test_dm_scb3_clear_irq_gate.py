import tempfile
import unittest
from pathlib import Path
from dm_scb3_clear_irq_gate import analyze,expected_address

class ClearIRQ(unittest.TestCase):
    def check(self,*,before=0x8221,mod=1,restore=0x8221,count=1,cycles=680,written=1,drop=False,double=False):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);g,t,c=(p/n for n in ('groups','tail','cad'))
            g.write_text('frame\tline\tstep\tpc\tsr\treason\tnext_frame\tnext_line\twritten\n'
                         f'1\t30\t2\t00bc06\t2000\tlate\t1\t33\t{written}\n')
            t.write_text('frame\tline\tpc\tsr\treason\twritten\td3\tbefore\tmodulo\trestore_count\trestore_address\trestore_cycles\n'
                         +('' if drop else f'1\t30\t00bc06\t2000\tlate\t{written}\t64\t{before}\t{mod}\t{count}\t{restore}\t{cycles}\n'))
            c.write_text(f'frame,updates\n1,{2 if double else 0}\n')
            return analyze(g,t,c)
    def test_exact_address_window(self):
        for pc in (0xbbfc,0xbc02,0xbc04,0xbc0c):self.assertEqual(expected_address(pc,64),0x8220)
        for pc in (0xbc06,0xbc08,0xbc0a):self.assertEqual(expected_address(pc,64),0x8221)
        self.assertEqual(expected_address(0xbc06,0xfffe),0x8200)
    def test_qualified(self):
        r=self.check();self.assertEqual(r['status'],'PASS')
        self.assertEqual(r['ack_to_restore']['missed']['median'],680)
        self.assertEqual(r['counts']['late'],1)
    def test_reject_bad_restore(self):
        for kw in (dict(before=0x8220),dict(mod=2),dict(restore=0x8220),dict(count=2),dict(cycles=-1),dict(double=True)):
            r=self.check(**kw);self.assertNotEqual(r['status'],'PASS')
    def test_missing_trace(self):
        self.assertEqual(self.check(drop=True)['status'],'INCOMPLETE')
    def test_formula_arithmetic_equivalence(self):
        for off in range(0x5a,0x6e):
            # Original unsigned CMP after SUBI #$A; new SUBQ writes X.
            intermediate=(off-0x5a-0xa)&0xffff
            old=int(intermediate<6)
            new=int(intermediate-6<0)
            for d3 in (0,1,2,63,64,0x258,0x7fff,0x8000,0xfffe,0xffff):
                self.assertEqual(((d3+2*old)&0xffff)>>1,((d3+2*new)&0xffff)>>1)
    def test_classifier_unsigned_word_equivalence(self):
        for pc in range(0x9900,0xeac6):
            offset=pc-0xbba2
            for subtraction,bound in ((0,0x6e),(0x70,0x49a),(0x70,0x788),(0x7f8,0xe0)):
                self.assertEqual(((offset-subtraction)&0xffff)<bound,
                                 ((offset-subtraction)&0xffffffff)<bound)
if __name__=='__main__':unittest.main()

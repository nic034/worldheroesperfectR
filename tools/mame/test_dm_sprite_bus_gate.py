import tempfile
import unittest
from pathlib import Path
from dm_sprite_bus_gate import analyze

class SpriteBus(unittest.TestCase):
    def check(self, row='1,2,1,2,0,0,2,0,0,0,0,10,22,12', count=2, summary=3, pc='00c39a', scope=''):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);c=p/'cad';t=p/'trace';pcs=p/'pcs';l=p/'log'
            c.write_text('segment,frame,period_cycles,updates\n1,2,100,0\n')
            t.write_text('segment,frame,address,data,modulo,reads,scb1,scb2,scb3,scb4,other,first_cycle,last_cycle,minimum_data_gap\n'+row+'\n')
            pcs.write_text(f'pc,kind,count\n{pc},address,1\n00c3c4,data,{count}\n')
            l.write_text(f'SPRITE_BUS frames=1 accesses={summary}\n'+scope)
            return analyze(c,t,pcs,l)
    def test_reconciled(self):
        r=self.check();self.assertEqual(r['status'],'PASS');self.assertEqual(r['minimum_observed_data_gap'],12)
    def test_wrong_region(self):
        self.assertEqual(self.check(row='1,2,1,2,0,0,1,0,0,0,0,10,22,12')['status'],'INCOMPLETE')
    def test_wrong_pc_count(self):
        self.assertEqual(self.check(count=3)['status'],'INCOMPLETE')
    def test_wrong_summary(self):
        self.assertEqual(self.check(summary=4)['status'],'INCOMPLETE')
    def test_scope_extension(self):
        self.assertEqual(self.check(pc='00c6b2')['status'],'INCOMPLETE')
        self.assertEqual(self.check(pc='00c6b2',scope='SPRITE_BUS_SCOPE v=2 ranges=bb5e-ce80\n')['status'],'PASS')
    def test_bad_time(self):
        self.assertEqual(self.check(row='1,2,1,2,0,0,2,0,0,0,0,10,122,12')['status'],'INCOMPLETE')

if __name__=='__main__':unittest.main()

import tempfile
import unittest
from pathlib import Path
from dm_deadline_diagnostic import analyze

class Deadlines(unittest.TestCase):
    def check(self,first=90,last=10,bus=True):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);c=p/'cad';b=p/'bus'
            c.write_text('segment,frame,period_cycles,updates,update_offset_cycles,interrupted_pc\n'
                         f'1,1,100,1,{first},e7b2\n1,2,100,0,-1,eaca\n1,3,100,1,{last},e7b2\n')
            b.write_text('segment,frame,address,data,modulo,reads,first_cycle,last_cycle\n'
                         '1,1,0,0,0,0,-1,-1\n'+('1,2,1,1,0,0,20,80\n' if bus else '1,2,0,0,0,0,-1,-1\n')+'1,3,0,0,0,0,-1,-1\n')
            return analyze(c,b)
    def test_short_phase_crossing(self):
        r=self.check();self.assertEqual(r['status'],'PASS')
        self.assertEqual(r['missed_cross_tab'],{'shorter_than_1_5_periods/bus':1})
        self.assertEqual(r['interval_max_cycles'],120)
    def test_long_gap_without_bus(self):
        r=self.check(last=90,bus=False)
        self.assertEqual(r['missed_cross_tab'],{'long_ge_1_5_periods/no_bus':1})
        self.assertEqual(r['interval_max_cycles'],200)
    def test_invalid_update(self):
        self.assertEqual(self.check(first=101)['status'],'INCOMPLETE')
if __name__=='__main__':unittest.main()

import tempfile
import unittest
from pathlib import Path
from dm_wait_counter_gate import analyze

class WaitCounter(unittest.TestCase):
    def check(self,write='0000',wait='0000',pc='927a'):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);c=p/'cad';t=p/'trace'
            c.write_text('segment,frame,period_cycles,updates,video_irqs\n1,2,100,1,1\n')
            t.write_text('segment,frame,cycle,event,pc,counter,mask\n'
                         '1,2,1,update,e7b2,ffff,ffff\n'
                         f'1,2,10,counter_write,{pc},{write},ffff\n'
                         f'1,2,15,wait,eac6,{wait},ffff\n')
            return analyze(c,t)
    def test_wrap(self):
        r=self.check();self.assertEqual(r['status'],'PASS');self.assertEqual(r['vblank_crossings'],{'1':1})
    def test_wrong_counter(self):
        self.assertEqual(self.check(write='0002')['status'],'INCOMPLETE')
    def test_wrong_wait(self):
        self.assertEqual(self.check(wait='ffff')['status'],'INCOMPLETE')
    def test_wrong_writer(self):
        self.assertEqual(self.check(pc='9280')['status'],'INCOMPLETE')
if __name__=='__main__':unittest.main()

import tempfile
import unittest
from pathlib import Path
from dm_vblank_beam_gate import analyze

class BeamGate(unittest.TestCase):
    def check(self,*,same=False,entry='f780',poll='fd00',entry_frame=None,policy=True,drop=False,natural=False):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);c,t,n,b=(p/x for x in ('cad','trace','native','beam'))
            c.write_text('segment,frame,period_cycles,updates,video_irqs,stage\n'+
                         ('1,2,100,1,1,16\n' if same else '1,1,100,1,0,16\n1,2,100,0,1,16\n'))
            fr=2 if same else 1
            t.write_text('segment,frame,cycle,event,pc,counter,mask\n'+
                         f'1,{fr},{1 if same else 90},update,e7b2,ffff,ffff\n'
                         '1,2,10,counter_write,927a,0000,ffff\n1,2,15,wait,eaca,0000,ffff\n')
            n.write_text('segment,frame,cycle,snapshot,actual,poll,sp_entry,sp_poll,fallback,bios_mode,input1,input2,hitstop1,hitstop2'+(',eligible_read' if natural else '')+'\n'
                         '1,2,15,ffff,0000,ffff,10f200,10f200,'+('65535,80,00,00,0,0,65535' if natural else '-1,80,00,00,0,0')+'\n')
            b.write_text('segment,frame,cycle,entry_frame,entry_beam,poll_beam\n'+
                         ('' if drop else f'1,2,15,{entry_frame if entry_frame is not None else fr},{entry},{poll}\n'))
            return analyze(c,t,n,b,require_boundary=policy)
    def test_cross_boundary(self):
        r=self.check();self.assertEqual(r['status'],'PASS');self.assertEqual(r['counts']['credit'],1)
    def test_same_frame_credit(self):
        r=self.check(same=True,entry='f801');self.assertEqual(r['status'],'FAIL')
        self.assertEqual(r['counts']['same_frame_credit'],1)
        self.assertEqual(self.check(same=True,entry='f801',policy=False)['status'],'PASS')
    def test_conservative_beam_bounds(self):
        for entry,poll in [('f800','fd00'),('7bff','fd00'),('f700','f7ff')]:
            self.assertEqual(self.check(entry=entry,poll=poll)['status'],'FAIL')
    def test_natural_crossing_must_obey_beam(self):
        r=self.check(natural=True);self.assertEqual(r['status'],'PASS');self.assertEqual(r['counts']['natural_crossing'],1)
        self.assertEqual(self.check(natural=True,same=True)['status'],'FAIL')
        self.assertEqual(self.check(natural=True,entry='f800')['status'],'FAIL')
    def test_incomplete_or_wrong_frame(self):
        self.assertEqual(self.check(drop=True)['status'],'INCOMPLETE')
        self.assertEqual(self.check(entry_frame=2)['status'],'INCOMPLETE')
if __name__=='__main__':unittest.main()

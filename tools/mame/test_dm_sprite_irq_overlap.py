import tempfile
import unittest
from pathlib import Path
from dm_sprite_irq_overlap import analyze

class SpriteIRQOverlap(unittest.TestCase):
    def run_case(self, extra='', qualified=True):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);c=p/'cad';b=p/'bus';ph=p/'phase'
            c.write_text('segment,frame,period_cycles,updates,update_offset_cycles,interrupted_pc\n'
                         '1,1,100,1,90,e7b2\n1,2,100,0,-1,eaca\n1,3,100,1,10,e7b2\n')
            b.write_text('segment,frame,address,data,modulo,reads,first_cycle,last_cycle,scb1,scb2,scb3,scb4\n'
                         '1,1,0,0,0,0,-1,-1,0,0,0,0\n1,2,1,2,0,0,20,80,2,0,0,0\n1,3,0,0,0,0,-1,-1,0,0,0,0\n')
            ph.write_text('segment,frame,cycle,event,pc,interrupted_pc,irq_id\n'+
                          ('1,2,40,raster_ack,10ea80,bc04,1\n1,2,90,raster_ack,10ea80,eaca,2\n' if qualified else '')+
                          '1,2,50,raster_ack,2f92b8,0,3\n'+extra)
            return analyze(c,b,ph)
    def test_bounds_and_qualified_ack_only(self):
        r=self.run_case()
        self.assertEqual(r['status'],'PASS')
        self.assertEqual(r['groups']['missed']['sums'],dict(qualified_ack=2,inside_ack=1,bus_active=1))
        self.assertEqual(r['groups']['missed']['top_inside_ack_pc'],{'bc04':1})
    def test_duplicate_and_outside(self):
        for row in ('1,2,50,raster_ack,10ea80,bc04,1\n','1,2,101,raster_ack,10ea80,bc04,4\n'):
            self.assertEqual(self.run_case(row)['status'],'INCOMPLETE')
    def test_absence_is_not_pass(self):
        self.assertEqual(self.run_case(qualified=False)['status'],'INCOMPLETE')
if __name__=='__main__':unittest.main()

import csv
import tempfile
import unittest
from pathlib import Path
from dm_cpu_cost_gate import analyze, COLUMNS, merge, intersect, overlap

class CpuCost(unittest.TestCase):
    def run_case(self, changes=None):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);cad=p/'cadence.csv';trace=p/'cpu-cost.csv';phase=p/'phase.csv'
            cad.write_text('segment,frame,period_cycles,updates,video_irqs,raster_irqs\n1,2,1000,1,1,2\n')
            phase.write_text('event,pc\nraster_ack,2f92b8\nraster_ack,10ea80\n')
            points=[('begin',1000,0,0,0,'10'),('irq1_enter',1010,0x901a,0x10f000,0x2100,'0'),('irq1_return',1030,0x92a0,0x10f000,0x2100,'0'),('sprite_enter',1100,0xbb60,0x10f010,0x2000,'0'),('object_enter',1200,0xbbc4,0x10f008,0x2000,'0'),('irq2_enter',1300,0x9020,0x10effc,0x2200,'0'),('irq2_return',1400,0x10eac8,0x10effc,0x2200,'0'),('object_return',1500,0xbbd0,0x10f00c,0x2000,'0'),('sprite_return',1600,0xbc12,0x10f010,0x2000,'0'),('update',1650,0xe7b4,0x10f010,0x2000,'0'),('end',2000,0,0,0,'2:4:1:0')]
            if changes:changes(points)
            with trace.open('w',newline='') as f:
                w=csv.writer(f);w.writerow(COLUMNS)
                for kind,t,pc,sp,sr,aux in points:w.writerow([1,2,kind,t,f'{pc:x}',f'{sp:x}',f'{sr:x}',aux])
            return analyze(cad,trace,phase)

    def test_span_and_qualified_ack(self):
        r=self.run_case();self.assertEqual(r['status'],'PASS');f=r['per_frame'][0]
        self.assertEqual((f['sprite_cycles'],f['sprite_irq_body_cycles'],f['sprite_minus_irq_body_cycles'],f['irq_body_cycles']),(500,100,400,120))
    def test_bad_return_stack(self):
        r=self.run_case(lambda p:p.__setitem__(7,('object_return',1500,0xbbd0,0x10f010,0x2000,'0')));self.assertEqual(r['status'],'INCOMPLETE')
    def test_bad_boundary(self):
        r=self.run_case(lambda p:p.__setitem__(-1,('end',2200,0,0,0,'2:4:1:0')));self.assertEqual(r['status'],'INCOMPLETE')
    def test_missing_update(self):
        self.assertEqual(self.run_case(lambda p:p.pop(9))['status'],'INCOMPLETE')
    def test_union(self):
        spans=merge([(10,20),(15,30),(40,50)]);self.assertEqual(spans,[(10,30),(40,50)]);self.assertEqual(overlap(spans,15,45),20);self.assertEqual(intersect(spans,[(5,17),(25,45)]),[(10,17),(25,30),(40,45)])

if __name__=='__main__':unittest.main()

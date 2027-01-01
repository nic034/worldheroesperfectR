import tempfile,unittest
from pathlib import Path
from dm_sprite_frame_pc_gate import analyze

class SpriteFramePC(unittest.TestCase):
    def run_case(self,kind='data',region='scb1',n=2,dup=False,agg=2,region_total=2):
        with tempfile.TemporaryDirectory() as d:
            c,b,p,t=(Path(d)/x for x in ('cad','bus','pcs','trace'))
            c.write_text('segment,frame,updates\n1,2,1\n1,3,0\n')
            b.write_text('segment,frame,address,data,modulo,reads,scb1,scb2,scb3,scb4,other\n'+f'1,2,0,2,0,0,{region_total},0,0,0,0\n1,3,0,0,0,0,0,0,0,0,0\n')
            p.write_text(f'pc,kind,count\n00c40c,data,{agg}\n')
            row=f'1,2,00c40c,{kind},{region},{n}\n'
            t.write_text('segment,frame,pc,kind,region,count\n'+row+(row if dup else ''))
            return analyze(c,b,p,t)
    def test_reconciled(self):
        r=self.run_case();self.assertEqual(r['status'],'PASS');self.assertEqual(r['classes']['updated']['top']['scb1'][0]['median_per_frame'],2)
    def test_wrong_aggregate(self):self.assertEqual(self.run_case(agg=3)['status'],'INCOMPLETE')
    def test_wrong_region(self):self.assertEqual(self.run_case(region='scb3')['status'],'INCOMPLETE')
    def test_wrong_frame_region_count(self):self.assertEqual(self.run_case(region_total=1)['status'],'INCOMPLETE')
    def test_duplicate(self):self.assertEqual(self.run_case(dup=True)['status'],'INCOMPLETE')
    def test_wrong_kind(self):self.assertEqual(self.run_case(kind='address')['status'],'INCOMPLETE')
if __name__=='__main__':unittest.main()

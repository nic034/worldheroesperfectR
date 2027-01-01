import tempfile
import unittest
from pathlib import Path
from dm_sprite_setup_gate import analyze

class SpriteSetup(unittest.TestCase):
    def check(self,rows='1,2,00c6b2,address,2,1,0\n1,2,00c878,modulo,1,1,0\n1,3,00c6b2,address,1,0,0\n',
              scope='SPRITE_BUS_SCOPE v=2 ranges=bb5e-ce80\n',pc_count=3):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);c,b,pcs,s,l=(p/k for k in ('cad','bus','pcs','setup','log'))
            c.write_text('segment,frame,updates\n1,2,0\n1,3,1\n')
            b.write_text('segment,frame,address,modulo\n1,2,2,1\n1,3,1,0\n')
            pcs.write_text(f'pc,kind,count\n00c6b2,address,{pc_count}\n00c878,modulo,1\n')
            s.write_text('segment,frame,pc,kind,count,same,partial\n'+rows)
            l.write_text(scope)
            return analyze(c,b,pcs,s,l)
    def test_expanded_scope(self):
        r=self.check()
        self.assertEqual(r['status'],'PASS')
        self.assertEqual(r['groups']['missed']['median']['address_same'],1)
        self.assertEqual(r['groups']['updated']['median']['address_same'],0)
    def test_partial_cannot_be_same(self):
        self.assertEqual(self.check(rows='1,2,00c6b2,address,2,2,1\n')['status'],'INCOMPLETE')
    def test_legacy_rejected(self):
        self.assertEqual(self.check(scope='')['status'],'INCOMPLETE')
    def test_pc_counts(self):
        self.assertEqual(self.check(pc_count=4)['status'],'INCOMPLETE')
    def test_duplicate(self):
        self.assertEqual(self.check(rows='1,2,00c6b2,address,1,0,0\n1,2,00c6b2,address,1,0,0\n')['status'],'INCOMPLETE')
    def test_missing_frame(self):
        self.assertEqual(self.check(rows='1,2,00c6b2,address,3,1,0\n1,2,00c878,modulo,1,1,0\n')['status'],'INCOMPLETE')
if __name__=='__main__':unittest.main()

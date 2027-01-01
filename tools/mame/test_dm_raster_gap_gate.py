import tempfile
import unittest
from pathlib import Path
from dm_raster_gap_gate import analyze

class RasterGapTest(unittest.TestCase):
    def check(self, mutate=lambda s:s, log=None):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);l=p/'log';t=p/'trace';c=p/'cad'
            l.write_text(log or 'RASTER samples=4 skipped=1\nRASTER_COVERAGE measured_frames=1 unmeasured_samples=4\n')
            c.write_text('frame,updates\n1,0\n2,1\n')
            t.write_text(mutate('frame\tline\tstep\tpc\tsr\treason\tnext_frame\tnext_line\twritten\n'
              '1\t24\t2\t00bc04\t2000\tpaired\t1\t26\t1\n'
              '1\t26\t2\t00bc06\t2000\tpaired\t1\t28\t0\n'
              '1\t28\t2\t00bc04\t2000\tlate\t1\t32\t1\n'
              '1\t32\t2\t00bc04\t2000\tearly_or_same\t1\t33\t0\n'
              '1\t33\t2\t00eaca\t2000\tframe_boundary\t2\t24\t1\n'
              '2\t24\t2\t00eaca\t2000\tstop\t-1\t-1\t0\n'))
            return analyze(l,t,c)
    def test_accounting(self):
        r=self.check()
        self.assertEqual(r['status'],'PASS')
        self.assertEqual(r['counts']['samples'],4)
        self.assertEqual(r['cadence_groups']['missed']['unmeasured'],3)
        self.assertEqual(r['cadence_groups']['updated']['stop'],1)
        self.assertEqual(r['pc_top']['skipped'],{'00bc06':1})
    def test_false_classification(self):
        self.assertEqual(self.check(lambda s:s.replace('\tlate\t','\tpaired\t'))['status'],'INCOMPLETE')
    def test_summary_disagreement(self):
        self.assertEqual(self.check(log='RASTER samples=4 skipped=0\nRASTER_COVERAGE measured_frames=1 unmeasured_samples=4\n')['status'],'INCOMPLETE')
    def test_missing_group(self):
        self.assertEqual(self.check(lambda s:s.replace('2\t24\t2\t00eaca\t2000\tstop\t-1\t-1\t0\n',''))['status'],'INCOMPLETE')
    def test_terminal_then_more(self):
        self.assertEqual(self.check(lambda s:s+'2\t26\t2\t00eaca\t2000\tpaired\t2\t28\t1\n')['status'],'INCOMPLETE')
if __name__=='__main__':unittest.main()

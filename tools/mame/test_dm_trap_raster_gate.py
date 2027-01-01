import tempfile
from pathlib import Path
import unittest
from dm_trap_raster_gate import analyze, compare

LOG='''TRAP_STATE f2434 J1 attaque=0991 air=true état=00c9
WHPR_RESULT trap_17 PASS
RASTER samples=64849 skipped=107 error_gt2=32 max_px=8 bad_frames_gt8=0 a6_ne_108000=0 outside_table=0 outside_table_writes=0
RASTER_VRAM next_address=1773 next_data=322 bad_resumes=0
RASTER_TIMING timer_reload=0180 max_ack_to_write=646
RASTER_COVERAGE measured_frames=1747 unmeasured_samples=512
RASTER_PALETTE reserved_attr_writes=0
RASTER_RESULT PASS stage=17 reset=0
'''
class TrapGate(unittest.TestCase):
    def run_log(self,content):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'trap_17.log';p.write_text(content)
            return analyze(p,'17')
    def test_good(self):
        self.assertEqual(self.run_log(LOG)['status'],'WITHIN_BOUND')
    def test_mechanical_pass_does_not_hide_floor_bug(self):
        self.assertEqual(self.run_log(LOG.replace('max_px=8','max_px=10').replace('bad_frames_gt8=0','bad_frames_gt8=2'))['status'],'OPEN')
    def test_incomplete(self):
        for bad in (LOG.replace('TRAP_STATE','OTHER'),LOG.replace('measured_frames=1747','measured_frames=2'),LOG.replace('RASTER_COVERAGE','OTHER'),LOG+LOG,LOG.replace('samples=64849','samples=0')):
            self.assertEqual(self.run_log(bad)['status'],'INCOMPLETE')
    def test_unsafe_writes(self):
        self.assertEqual(self.run_log(LOG.replace('bad_resumes=0','bad_resumes=1'))['status'],'OPEN')
    def test_strict_comparison(self):
        before=self.run_log(LOG.replace('max_px=8','max_px=10').replace('bad_frames_gt8=0','bad_frames_gt8=2'))
        after=self.run_log(LOG)
        self.assertEqual(compare(before,after)['status'],'PASS')
        self.assertEqual(compare(before,self.run_log(LOG.replace('646','647')))['status'],'REGRESSION')
        self.assertEqual(compare(before,self.run_log(LOG.replace('512','513')))['status'],'REGRESSION')
        self.assertEqual(compare(before,self.run_log(LOG.replace('f2434','f2435')))['status'],'INCOMPLETE')
        self.assertEqual(compare(before,self.run_log(LOG.replace('0180','0301')))['status'],'REGRESSION')

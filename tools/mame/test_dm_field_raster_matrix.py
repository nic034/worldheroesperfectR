import tempfile
from pathlib import Path
import unittest
from dm_field_raster_matrix import analyze_log, compare

FIXTURE = '''WHPR_RESULT decor_17 PASS
RASTER_VRAM next_address=11 next_data=12 bad_resumes=0
RASTER_TIMING timer_reload=0301 max_ack_to_write=646
RASTER_COVERAGE measured_frames=1021 unmeasured_samples=4
RASTER_RESULT PASS stage=17 reset=0
RASTER_FLOOR_RESULT PASS stage=17 samples=20000 max_px=7 bad_frames_gt8=0 outside_table_writes=0 measured_frames=1021
'''


class MatrixObserver(unittest.TestCase):
    def analyze(self, content):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'run.log'
            path.write_text(content)
            return analyze_log(path)

    def test_complete(self):
        record=self.analyze(FIXTURE)
        self.assertTrue(record['valid'])
        self.assertEqual(compare(record,record),'PASS')

    def test_short_run(self):
        self.assertEqual(compare(self.analyze(FIXTURE),self.analyze(FIXTURE.replace('1021','102'))),'INCOMPLETE')

    def test_missing_line(self):
        self.assertFalse(self.analyze(FIXTURE.splitlines()[0])['valid'])

    def test_known_bad(self):
        old=self.analyze(FIXTURE.replace('max_px=7','max_px=9').replace('bad_frames_gt8=0','bad_frames_gt8=1').replace('RASTER_FLOOR_RESULT PASS','RASTER_FLOOR_RESULT FAIL'))
        good=self.analyze(FIXTURE)
        self.assertEqual(compare(old,old),'OPEN')
        self.assertEqual(compare(old,good),'PASS')
        self.assertEqual(compare(good,old),'REGRESSION')

    def test_vram_resume_rejected(self):
        good=self.analyze(FIXTURE)
        bad=self.analyze(FIXTURE.replace('bad_resumes=0','bad_resumes=1'))
        self.assertEqual(compare(good,bad),'REGRESSION')

    def test_timing_regression(self):
        good=self.analyze(FIXTURE)
        bad=self.analyze(FIXTURE.replace('646','647'))
        self.assertEqual(compare(good,bad),'REGRESSION')
        self.assertEqual(compare(good,self.analyze(FIXTURE.replace('0301','0310'))),'REGRESSION')

    def test_coverage_regression(self):
        good=self.analyze(FIXTURE)
        bad=self.analyze(FIXTURE.replace('unmeasured_samples=4','unmeasured_samples=5'))
        self.assertEqual(compare(good,bad),'REGRESSION')

    def test_missing_or_inconsistent_coverage(self):
        for variant in (FIXTURE.replace('RASTER_COVERAGE','OTHER'),
                        FIXTURE + 'RASTER_COVERAGE measured_frames=1021 unmeasured_samples=4\n',
                        FIXTURE.replace('COVERAGE measured_frames=1021','COVERAGE measured_frames=1022'),
                        FIXTURE.replace('samples=20000','samples=0')):
            self.assertFalse(self.analyze(variant)['valid'])

    def test_missing_timing(self):
        bad=self.analyze(FIXTURE.replace('max_ack_to_write','unknown'))
        self.assertEqual(compare(self.analyze(FIXTURE),bad),'INCOMPLETE')

if __name__=='__main__': unittest.main()

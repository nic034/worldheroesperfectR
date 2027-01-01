import tempfile,unittest
from pathlib import Path
from cpu_recovery_release_gate import recovery

class RecoveryGateTests(unittest.TestCase):
    def runlog(self,lines):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);p=Path(d.name)/'run.log';p.write_text(lines);return p
    def test_completed(self):
        p=self.runlog('RECOVERY_RESULT PASS reason=third_fall_and_next_match victim=2 attempts=3 recovered=2 falls=0 frames=6727\n')
        self.assertEqual(recovery(p,'third_fall_and_next_match',3,2,2)['frames'],6727)
    def test_missing(self):
        with self.assertRaises(ValueError):recovery(self.runlog('RECOVERY_INJECT\n'),'third_fall_and_next_match',3,2,2)
    def test_wrong_recovery(self):
        p=self.runlog('RECOVERY_RESULT PASS reason=third_fall_and_next_match victim=2 attempts=1 recovered=0 falls=0 frames=4762\n')
        with self.assertRaises(ValueError):recovery(p,'third_fall_and_next_match',3,2,2)
    def test_duplicate(self):
        line='RECOVERY_RESULT PASS reason=third_fall_and_next_match victim=2 attempts=3 recovered=2 falls=0 frames=6727\n'
        with self.assertRaises(ValueError):recovery(self.runlog(line+line),'third_fall_and_next_match',3,2,2)

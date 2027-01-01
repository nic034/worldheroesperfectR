"""ROM-free tests for matching independent geometry and cadence references."""
import json
from pathlib import Path
import tempfile
import unittest
from dm_raster_release_gate import compare, load_runs

K = ('aes:japan','dm','16','kidd-upper',1)
BASE = dict(frames=1198, attempt=0, zero_update_frames=8, double_update_frames=0,
            frames_without_video_irq_ack=0, samples=40000, skipped=10, max_px=5,
            bad_frames_gt8=0, outside_table_writes=0, measured_frames=1199,
            unmeasured_samples=5, timer_reload='0301', max_ack_to_write=1022,
            bad_resumes=0, reserved_palette_writes=0)
TARGET = BASE | dict(zero_update_frames=0, max_px=8, max_ack_to_write=1090, timer_reload='0603')
GOOD = BASE | dict(zero_update_frames=0, max_px=4, max_ack_to_write=1000)

class IndependentGate(unittest.TestCase):
    def test_two_independent_references(self):
        self.assertEqual(compare(BASE, GOOD, TARGET), [])
        self.assertIn('cadence target not met', compare(BASE, GOOD | dict(zero_update_frames=1), TARGET))
        self.assertIn('floor geometry regressed', compare(BASE, GOOD | dict(max_px=6), TARGET))
        self.assertIn('native raster period changed', compare(BASE, GOOD | dict(timer_reload='0603'), TARGET))
        self.assertIn('peak IRQ latency increased', compare(BASE, GOOD | dict(max_ack_to_write=1023), TARGET))

    def test_replay_phase_and_coverage(self):
        self.assertIn('replay length or boot phase changed', compare(BASE, GOOD | dict(attempt=60), TARGET))
        self.assertIn('raster frame coverage decreased', compare(BASE, GOOD | dict(measured_frames=1198), TARGET))
        self.assertIn('more unmeasured raster groups', compare(BASE, GOOD | dict(unmeasured_samples=6), TARGET))
        self.assertIn('VRAM safety violation', compare(BASE, GOOD | dict(bad_resumes=1), TARGET))
        self.assertIn('more skipped raster samples', compare(BASE, GOOD | dict(skipped=11), TARGET))

    def make_run(self, folder, **overrides):
        folder.mkdir(parents=True, exist_ok=True)
        run=folder/'run1';run.mkdir()
        record=dict(zip(('profile','mode','stage','case','side'),K)) | {
            'status':'PASS','log':'run1','raster':BASE}
        record.update({field:BASE[field] for field in ('frames','attempt','zero_update_frames',
                        'double_update_frames','frames_without_video_irq_ack')})
        data=dict(mame_version='0.276', rom_sha256='0'*64, target_video_hz=59.185606,
                  mirror=False,defense='neutral',turbo_movement=False,native_turbo=None,
                  packed_palettes=True,phase_trace=True,results=[record])
        data.update(overrides)
        (folder/'results.json').write_text(json.dumps(data))
        (run/'run.log').write_text(
            'RASTER samples=40000 skipped=10 max_px=5 bad_frames_gt8=0 outside_table_writes=0\n'
            'RASTER_VRAM next_address=12 next_data=22 bad_resumes=0\n'
            'RASTER_TIMING timer_reload=0301 max_ack_to_write=1022\n'
            'RASTER_COVERAGE measured_frames=1199 unmeasured_samples=5\n'
            'RASTER_PALETTE reserved_attr_writes=0\n'
            'RASTER_RESULT PASS stage=16 reset=0\n')
        return run

    def test_actual_log_and_mismatched_configuration(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            run=self.make_run(folder/'a')
            _, rows=load_runs([folder/'a'],[K])
            self.assertEqual(rows[K],BASE)
            self.make_run(folder/'b',defense='guard')
            with self.assertRaisesRegex(ValueError,'inconsistent ROM or replay settings'):
                load_runs([folder/'a',folder/'b'],[K])
            text=(run/'run.log').read_text()
            (run/'run.log').write_text(text.replace('max_px=5','max_px=0'))
            with self.assertRaisesRegex(ValueError,'JSON/log disagree'):
                load_runs([folder/'a'],[K])

    def test_debugger_trace_never_qualifies_as_target(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            run=self.make_run(folder/'a')
            with (run/'run.log').open('a') as f:
                f.write('CPU_COST frames=1198\n')
            for geometry in (True, False):
                with self.assertRaisesRegex(ValueError,'diagnostic only'):
                    load_runs([folder/'a'],[K],require_geometry=geometry)

    def test_vblank_probe_not_eligible_even_without_geometry(self):
        for metadata in (True, False):
            with tempfile.TemporaryDirectory() as temp:
                folder = Path(temp)
                run = self.make_run(folder/'a', vblank_credit_probe=metadata)
                if not metadata:
                    with (run/'run.log').open('a') as f:
                        f.write('VBLANK_CREDIT_PROBE diagnostic_only=1\n')
                for geometry in (True, False):
                    with self.assertRaisesRegex(ValueError,'diagnostic only'):
                        load_runs([folder/'a'],[K],require_geometry=geometry)

    def test_native_credit_missing_raw_trace_not_eligible(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            self.make_run(folder/'a', native_wait_fallback_pc='e886')
            for geometry in (True, False):
                with self.assertRaisesRegex(ValueError,'native VBlank accounting'):
                    load_runs([folder/'a'],[K],require_geometry=geometry)

    def test_gap_trace_requires_raw_accounting(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            self.make_run(folder/'a', raster_gap_trace=True)
            for geometry in (True, False):
                with self.assertRaisesRegex(ValueError,'raster group accounting'):
                    load_runs([folder/'a'],[K],require_geometry=geometry)

    def test_clear_tail_trace_requires_raw_accounting(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            self.make_run(folder/'a', clear_tail_irq_trace=True)
            for geometry in (True, False):
                with self.assertRaisesRegex(ValueError,'SCB3 clear-tail accounting'):
                    load_runs([folder/'a'],[K],require_geometry=geometry)

    def test_single_read_missing_raw_trace_not_eligible(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            self.make_run(folder/'a', native_wait_eligible_pc='e884')
            with self.assertRaisesRegex(ValueError,'native VBlank accounting'):
                load_runs([folder/'a'],[K])

    def test_frame_pc_trace_requires_raw_accounting(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            self.make_run(folder/'a', sprite_pc_frame_trace=True)
            with self.assertRaisesRegex(ValueError,'sprite frame-PC accounting'):
                load_runs([folder/'a'],[K])

    def test_no_missing_or_duplicate_cases(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            self.make_run(folder/'a')
            self.make_run(folder/'b')
            with self.assertRaisesRegex(ValueError,'duplicate replay'):
                load_runs([folder/'a',folder/'b'],[K])
            with self.assertRaisesRegex(ValueError,'missing replays'):
                load_runs([folder/'a'],[K,('aes:japan','dm','19','kidd-upper',1)])

if __name__ == '__main__':
    unittest.main()

import tempfile
import unittest
from pathlib import Path
from dm_raster_context_gate import analyze, COLUMNS


class ContextGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.log = Path(self.temp.name) / 'log'
        self.trace = Path(self.temp.name) / 'trace.tsv'
        self.summary = ('RASTER_CONTEXT contexts=2 observed=1 unresolved=1 '
                        'mod_checks=1 mod_replaced=0 mod_unresolved=0 mod_errors=0 mod_started=1 mod_terminal=0 mod_partial=0')
        self.row = '123\t24\t00bc00\t8000\tffff\t00bc02\twrite\t8000\tffff'
        self.log.write_text(self.summary+'\n')
        self.trace.write_text('\t'.join(COLUMNS)+'\n'+self.row+'\n')

    def test_pass_requires_real_coverage(self):
        result = analyze(self.log, self.trace)
        self.assertEqual('PASS', result['status'])
        self.assertEqual({'write': 1}, result['pcs']['00bc00']['accesses'])

    def test_absent_summary_is_incomplete(self):
        self.log.write_text('RASTER_RESULT PASS stage=17 reset=0\n')
        self.assertEqual('INCOMPLETE', analyze(self.log,self.trace)['status'])

    def test_zero_checks_is_incomplete(self):
        self.log.write_text(self.summary.replace('mod_checks=1','mod_checks=0'))
        self.assertEqual('INCOMPLETE', analyze(self.log,self.trace)['status'])

    def test_mismatch_accounting(self):
        self.log.write_text(self.summary.replace('unresolved=1','unresolved=0'))
        self.assertEqual('INCOMPLETE', analyze(self.log,self.trace)['status'])

    def test_trace_missing_row(self):
        self.trace.write_text('\t'.join(COLUMNS)+'\n')
        self.assertEqual('INCOMPLETE', analyze(self.log,self.trace)['status'])

    def test_malformed_trace_value(self):
        self.trace.write_text('\t'.join(COLUMNS)+'\n'+self.row.replace('ffff','oops')+'\n')
        self.assertEqual('INCOMPLETE', analyze(self.log,self.trace)['status'])

    def test_detected_mod_error(self):
        self.log.write_text(self.summary.replace('mod_errors=0','mod_errors=1')+
                            '\nRASTER_MOD_MISMATCH frame=123 line=24\n')
        self.assertEqual('FAIL', analyze(self.log,self.trace)['status'])

    def test_pending_mod_is_open(self):
        self.log.write_text(self.summary.replace('mod_unresolved=0','mod_unresolved=1').replace('mod_started=1','mod_started=2'))
        self.assertEqual('OPEN', analyze(self.log,self.trace)['status'])

    def test_terminal_register_equal_closes_pending_guard_separately(self):
        self.log.write_text(self.summary.replace('mod_started=1','mod_started=2').replace('mod_terminal=0','mod_terminal=1'))
        self.assertEqual('PASS', analyze(self.log,self.trace)['status'])

    def test_guard_accounting_mismatch(self):
        self.log.write_text(self.summary.replace('mod_started=1','mod_started=2'))
        self.assertEqual('INCOMPLETE', analyze(self.log,self.trace)['status'])

    def test_partial_write_is_open(self):
        self.log.write_text(self.summary.replace('mod_partial=0','mod_partial=1'))
        self.assertEqual('OPEN', analyze(self.log,self.trace)['status'])

    def test_duplicate_summary(self):
        self.log.write_text(self.summary+'\n'+self.summary+'\n')
        self.assertEqual('INCOMPLETE', analyze(self.log,self.trace)['status'])

    def test_mode_runner_gate_cannot_ignore_unresolved_audit(self):
        from test_modes import raster_context_result
        decor = self.log.parent / 'decor_17-raster'
        decor.mkdir()
        (decor / 'raster_context.tsv').write_bytes(self.trace.read_bytes())
        self.assertIsNone(raster_context_result('decor_17',self.log,self.log.parent))
        self.log.write_text(self.summary.replace('mod_unresolved=0','mod_unresolved=1').replace('mod_started=1','mod_started=2'))
        self.assertIn('OPEN',raster_context_result('decor_17',self.log,self.log.parent))
        self.log.write_text(self.summary.replace('mod_checks=1','mod_checks=0'))
        self.assertIn('INCOMPLETE',raster_context_result('decor_17',self.log,self.log.parent))

    def test_lua_error_is_incomplete(self):
        self.log.write_text(self.summary+'\n[LUA ERROR] trace aborted\n')
        self.assertEqual('INCOMPLETE', analyze(self.log,self.trace)['status'])

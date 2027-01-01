import tempfile
import unittest
from pathlib import Path
from dm_sprite_transfer_gate import analyze, PREFIX

class SpriteTransfer(unittest.TestCase):
    def run_case(self, rows, summary=None, require_cc=False, legacy=False, require_scb3=False):
        with tempfile.TemporaryDirectory() as d:
            log=Path(d)/'run.log'; trace=Path(d)/'sprite_transfer.tsv'
            log.write_text(f'SPRITE_TRANSFER samples={len(rows) if summary is None else summary}\n')
            header=PREFIX+('return_pc' if legacy else 'stack_long_after_exception',)
            trace.write_text('\t'.join(header)+'\n'+''.join('\t'.join(row)+'\n' for row in rows))
            return analyze(log,trace,require_cc=require_cc,require_scb3=require_scb3)

    def row(self, pc='00cc6a', addr='8458', col='0058', mod='0200', a0='00100480', a2='003c0002'):
        return ['2568','230',pc,addr,mod,*['00000000']*8,a0,'00000000',a2,*['00000000']*3,col,'0000bbce']

    def test_observed_formula(self):
        r=self.run_case([self.row(),self.row(pc='00cc80',addr='8453',col='0053',mod='fe01')],require_cc=True)
        self.assertEqual((r['status'],r['scb4_window']),('PASS',2))

    def test_wrong_address(self):
        self.assertEqual(self.run_case([self.row(addr='8459')])['status'],'FAIL')

    def test_invalid_object(self):
        self.assertEqual(self.run_case([self.row(a0='00200480')])['status'],'FAIL')

    def test_bad_modulo(self):
        self.assertEqual(self.run_case([self.row(mod='0001')])['status'],'FAIL')

    def test_wrong_data_register(self):
        self.assertEqual(self.run_case([self.row(a2='003c0000')])['status'],'FAIL')

    def test_empty_coverage(self):
        self.assertEqual(self.run_case([],require_cc=True)['status'],'NO_COVERAGE')
        self.assertEqual(self.run_case([])['status'],'NO_COVERAGE')

    def test_no_cc_in_fresh(self):
        r=self.run_case([self.row(pc='00cb2c')],require_cc=True)
        self.assertEqual((r['status'],r['fresh_window']),('NO_COVERAGE',1))

    def test_wrong_count(self):
        self.assertEqual(self.run_case([self.row()],summary=2)['status'],'INCOMPLETE')

    def test_invalid_pc(self):
        self.assertEqual(self.run_case([self.row(pc='00ccff')])['status'],'INCOMPLETE')

    def test_scb3_after_write(self):
        r=self.row(pc='00bcca',addr='82fe',col='00fd',mod='0001');r[5]='000001fa'
        self.assertEqual(self.run_case([r],require_scb3=True)['scb3_after_write'],1)
        self.assertEqual(self.run_case([r],require_scb3=True)['status'],'PASS')
        r[3]='82fd';self.assertEqual(self.run_case([r],require_scb3=True)['status'],'FAIL')

    def test_scb3_required(self):
        self.assertEqual(self.run_case([self.row()],require_scb3=True)['status'],'NO_COVERAGE')

    def test_legacy_recording(self):
        self.assertEqual(self.run_case([self.row()],legacy=True)['status'],'PASS')

if __name__=='__main__':unittest.main()

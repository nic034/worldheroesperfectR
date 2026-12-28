"""ROM-free regression checks for the gate and config preflight."""
import tempfile
from pathlib import Path
import unittest
from cold_audio_matrix import validate
from retroarch_audio_preflight import inspect

def sample(case):
    lines=['CORE name=Geolith version=0.5.1 observer=1']
    for cycle in range(2):
        lines.append(f'COMBAT cycle={cycle} frame=2000 country=2 mvs=128 mode=0 speed=0')
        for index in range(3):
            muted=index==1
            signal='SINK_MUTED' if muted else 'SIGNAL'
            n=0 if muted else 110000
            lines.append(f'WINDOW cycle={cycle} phase=combat index={index} frame=2400 samples=112640 '
                         f'raw_l=110000 raw_r=110000 peak_l=4000 peak_r=4000 energy_l=100000000 '
                         f'energy_r=100000000 sink_l={n} sink_r={n} nmi_on=120 nmi_samples=120 '
                         f'replay_mute_nonzero=0 commands=10 simulated_mute={int(muted)} class={signal} expect={signal}')
        lines.append(f'CYCLE cycle={cycle} status=PASS windows=3')
    lines.append('RESULT status=PASS cold=1 reset=1')
    return '\n'.join(lines)

class GateTests(unittest.TestCase):
    def setUp(self):
        self.case={'system':'mvs','region':'eu','observer':True,'seed':False,
                   'mode':'normal','speed':'normal','mute':True}
        self.log=sample(self.case)
        self.core='Loading sp-s2.sp1\n'
    def check(self,log=None,core=None,rc=0):
        return validate(self.log if log is None else log,self.core if core is None else core,self.case,rc)
    def test_pass(self):self.assertEqual(self.check()['status'],'PASS')
    def test_wrong_bios(self):self.assertEqual(self.check(core='Loading sp-u2.sp1\n')['status'],'FAIL')
    def test_core_silent(self):self.assertEqual(self.check(log=self.log.replace('raw_l=110000','raw_l=0'))['status'],'FAIL')
    def test_no_nmi(self):self.assertEqual(self.check(log=self.log.replace('nmi_on=120','nmi_on=0'))['status'],'FAIL')
    def test_mute_false_positive(self):self.assertEqual(self.check(log=self.log.replace('class=SINK_MUTED','class=SIGNAL'))['status'],'FAIL')
    def test_no_reset(self):self.assertEqual(self.check(log='\n'.join(l for l in self.log.splitlines() if 'cycle=1' not in l))['status'],'FAIL')
    def test_no_seed_loaded(self):
        self.case.update(seed=True,seed_nv=True)
        self.assertEqual(self.check()['status'],'FAIL')
    def test_bad_exit(self):self.assertEqual(self.check(rc=1)['status'],'FAIL')
    def test_preflight(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)/'base.cfg';override=Path(d)/'override.cfg'
            base.write_text('audio_enable = "true"\naudio_mute_enable = "false"\naudio_volume = "0.0"\n')
            override.write_text('audio_mute_enable = "true"\n')
            result=inspect([base,override])
            self.assertEqual(result['status'],'BLOCKER')
            self.assertEqual(result['effective']['audio_mute_enable']['layer'],1)
            self.assertIn('global_audio_muted',result['blockers'])
    def test_preflight_unresolved_include(self):
        with tempfile.TemporaryDirectory() as d:
            cfg=Path(d)/'test.cfg';cfg.write_text('#include "unknown.cfg"\n')
            self.assertEqual(inspect([cfg])['status'],'CHECK')

if __name__=='__main__':unittest.main()

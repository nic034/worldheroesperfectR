#!/usr/bin/env python3
"""ROM-free regression checks for the strict transition/raster release gate."""
import contextlib
import io
import json
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import test_deathmatch_transitions as runner


ROUTE = [0x17, 0x16]


def row(i, stage, previous, turbo=False, **changes):
    fields = {'frame': 1000*i, 'index': i, 'from': previous, 'to': stage,
              'bank': runner.BANKS[stage], 'speed': 0xa5 if turbo else 0,
              'active': 180, 'acks': 200, 'samples': 200, 'measured': 179,
              'writes': 199, 'maxpx': 8, 'badframes': 0, 'outside': 0,
              'bada6': 0, 'resumes': 5, 'badresume': 0, 'maxcycles': 600}
    fields.update(changes)
    return fields


def marker(fields, tag):
    hex_keys = {'from','to','speed','stage','mask','sr','pc','classifier'}
    return 'DM_TRANSITION event=' + tag + ' ' + ' '.join(
        f'{k}={v:06x}' if k in ('pc','classifier') else
        f'{k}={v:x}' if k in hex_keys else f'{k}={v}'
        for k, v in fields.items())


def bank(**changes):
    fields = {'frame': 1500, 'edge': 1, 'from': 0x17, 'to': 0x16,
              'oldbank': 4, 'newbank': 3, 'stage': 0x16, 'mask': 0xffff,
              'sr': 0x2700, 'pc': 0x04d5fa, 'classifier': 0x2f9e3e}
    fields.update(changes)
    return marker(fields, 'bank')


def terminal(count=1):
    return ('DM_TRANSITION_RESULT PASS reason=none fights=2 wins=1 edges=1 '
            f'exceptions=0 reset=0 bank_writes={count}')


class TransitionGateTests(unittest.TestCase):
    def parse(self, *, speed='standard', bank_lines=None, first=None, second=None,
              extra=(), result=None, require_bank=True):
        turbo = speed == 'turbo'
        if bank_lines is None:
            bank_lines = [bank()]
        if result is None:
            result = [terminal(len(bank_lines))]
        lines = [marker(row(1, 0x17, 0, turbo, **(first or {})), 'qualified'),
                 *bank_lines,
                 marker(row(2, 0x16, 0x17, turbo, **(second or {})), 'qualified'),
                 *extra,*result]
        with tempfile.TemporaryDirectory() as d:
            log=Path(d)/'mame.log'
            log.write_text('\n'.join(lines)+'\n')
            c=runner.parse(log, ROUTE, speed, require_bank=require_bank)
        c.update(version='after',speed=speed,walk=0,route=ROUTE)
        return c

    def verdict(self, *cases, versions=('after',)):
        return runner.release_gate(cases,runner.summarize(cases),[ROUTE],versions)

    def test_full_paths_include_all_64_ordered_pairs_exactly_once(self):
        paths=runner.walks()
        edges=[(a,b) for w in paths for a,b in zip(w,w[1:])]
        self.assertEqual(len(edges),64)
        self.assertEqual(set(edges),{(a,b) for a in runner.STAGES for b in runner.STAGES})
        self.assertTrue(all(2<=len(w)<=12 for w in paths))

    def test_clean_both_speeds_pass(self):
        s,t=self.parse(),self.parse(speed='turbo')
        self.assertTrue(s['transition_pass'] and s['raster_pass'] and s['bank_verified'])
        self.assertTrue(self.verdict(s,t)['pass'])

    def test_floor_alert_blocks_release_without_reclassifying_transition(self):
        for pixels in (12,28):
            with self.subTest(pixels=pixels):
                s=self.parse(second={'maxpx':pixels,'badframes':1})
                self.assertTrue(s['transition_pass'])
                self.assertFalse(s['raster_pass'])
                self.assertFalse(self.verdict(s,self.parse(speed='turbo'))['pass'])

    def test_first_fight_floor_error_not_ignored(self):
        s=self.parse(first={'maxpx':12,'badframes':1})
        self.assertFalse(self.verdict(s,self.parse(speed='turbo'))['pass'])

    def test_bad_resume_or_table_or_a6_cannot_pass_raster(self):
        for k in ('badresume','outside','bada6'):
            with self.subTest(metric=k): self.assertFalse(self.parse(second={k:1})['raster_pass'])

    def test_missing_or_duplicate_native_bank_events_fail(self):
        for events in ([],[bank(),bank()]):
            with self.subTest(events=events): self.assertFalse(self.parse(bank_lines=events)['pass'])

    def test_invalid_bank_word_interrupt_mask_frame_and_classifier_fail(self):
        for changes in ({'mask':0xff},{'sr':0x2200},{'frame':500},{'classifier':0x2f7dae},{'newbank':5}):
            with self.subTest(changes=changes): self.assertFalse(self.parse(bank_lines=[bank(**changes)])['pass'])

    def test_explicit_diagnostic_no_bank_is_not_release_pass(self):
        c=self.parse(bank_lines=[],require_bank=False)
        self.assertTrue(c['transition_pass'])
        self.assertFalse(c['bank_verified'])
        self.assertFalse(self.verdict(c,self.parse(speed='turbo'))['pass'])

    def test_malformed_bank_marker_fails_not_crashes(self):
        for line in (bank().replace('oldbank=4','oldbank=z'),bank()+' mask=ffff',bank().replace(' classifier=2f9e3e','')):
            with self.subTest(line=line): self.assertFalse(self.parse(bank_lines=[line])['pass'])

    def test_undercovered_or_inconsistent_marker_fails(self):
        for changes in ({'measured':169},{'samples':1},{'maxpx':12,'badframes':0},{'resumes':0},{'writes':201}):
            with self.subTest(changes=changes): self.assertFalse(self.parse(second=changes)['pass'])

    def test_terminal_marker_must_be_unique_and_match_event_count(self):
        for result in ([],[terminal(),terminal()],[terminal(0)],[terminal()+' junk=1']):
            with self.subTest(result=result): self.assertFalse(self.parse(result=result)['pass'])

    def test_observer_error_rejects_case(self):
        self.assertFalse(self.parse(extra=['LUA ERROR injected']).get('pass'))

    def test_diagnostics_retained(self):
        line=('DM_TRANSITION event=floor_alert frame=1500 delta=12 interrupted_pc=000100 '
              'interrupted_sr=2000 sample_line=58 pair_step=2 irq_floor_writes=0 '
              'last_irq_writer=000000 first_main_kind=address first_main_pc=000200 first_main_address=8432')
        self.assertEqual(self.parse(extra=[line])['diagnostic_events'],[line])

    def test_missing_or_wrong_route_and_speed_do_not_qualify(self):
        self.assertFalse(self.verdict(self.parse())['pass'])
        c=self.parse(speed='turbo'); c['route']=[0x17,0x18]
        self.assertFalse(self.verdict(self.parse(),c)['pass'])

    def test_duplicate_clean_case_cannot_hide_visual_failure(self):
        bad=self.parse(second={'maxpx':28,'badframes':1}); clean=self.parse()
        summary=runner.summarize([bad,clean])['after']['standard']
        self.assertEqual(summary['edges']['17->16']['maxpx'],28)
        self.assertEqual(summary['duplicate_edges'],['17->16'])
        self.assertTrue(summary['raster_alerts'])

    def test_matched_baseline_cycle_peak_regression_blocks_candidate(self):
        prior=[self.parse(speed=s) for s in runner.SPEEDS]
        for c in prior: c['version']='before'
        clean=[self.parse(speed=s) for s in runner.SPEEDS]
        self.assertTrue(self.verdict(*prior,*clean,versions=('before','after'))['pass'])
        slow=self.parse(second={'maxcycles':601})
        self.assertFalse(self.verdict(*prior,slow,clean[1],versions=('before','after'))['pass'])

    def run_mock_mvs(self, alert):
        """Exercise CLI orchestration with an in-memory emulator stand-in."""
        seen=[]
        def fake_run(cmd, *, cwd, env, stdout, stderr, timeout):
            route=[int(s,16) for s in env['WHPR_TRANSITION_ROUTE'].split(',')]
            speed=env['WHPR_DECOR_SPEED']
            seen.append((cmd,env['DRIVE_SCRIPT'],route,speed))
            for i, stage in enumerate(route,1):
                previous=route[i-2] if i>1 else 0
                if i>1:
                    print(bank(frame=1000*i-500,edge=i-1,**{'from':previous,'to':stage},
                               oldbank=runner.BANKS[previous],newbank=runner.BANKS[stage],stage=stage),file=stdout)
                changes={}
                if (alert and speed=='turbo' and route in runner.critical_walks()
                        and (previous,stage)==(0x19,0x17)):
                    changes={'maxpx':28,'badframes':1}
                print(marker(row(i,stage,previous,speed=='turbo',**changes),'qualified'),file=stdout)
            n=len(route)
            print(f'DM_TRANSITION_RESULT PASS reason=none fights={n} wins={n-1} edges={n-1} exceptions=0 reset=0 bank_writes={n-1}',file=stdout)
            return subprocess.CompletedProcess(cmd,0)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); inputs=root/'inputs'; inputs.mkdir()
            for name in ('neogeo.xml','whpdm.zip'):
                (inputs/name).write_text('synthetic fixture only')
            out=root/'out'
            args=['runner','--mame',str(root/'mock-mame'),'--bios-dir',str(root),
                  '--after',str(inputs),'--out',str(out),'--system','neogeo','--workers','2']
            with mock.patch.object(sys,'argv',args),mock.patch.object(runner.subprocess,'run',side_effect=fake_run),contextlib.redirect_stdout(io.StringIO()):
                rc=runner.main()
            report=json.loads((out/'matrix-results.json').read_text())
        self.assertEqual(len(seen),16)
        self.assertCountEqual([w for _,_,w,s in seen if s=='standard'],runner.full_walks())
        self.assertTrue(all('neogeo' in cmd and '-cart' not in cmd and script.endswith('deathmatch_transition_mvs_bank.lua') for cmd,script,_,_ in seen))
        self.assertEqual(report['release_gate']['expected_edges_per_speed'],64)
        self.assertTrue(all(report['summary']['after'][s]['qualified']==64 for s in runner.SPEEDS))
        self.assertTrue(all(c['transition_pass'] and c['bank_verified'] for c in report['cases']))
        self.assertEqual(report['release_gate']['pass'],not alert)
        self.assertEqual(rc,int(alert))

    def test_mvs_cli_selects_late_bank_tap_and_qualifies_clean_full_matrix(self):
        self.run_mock_mvs(False)

    def test_mvs_cli_rejects_visual_glitch_despite_all_transition_passes(self):
        self.run_mock_mvs(True)

    def test_archived_mvs_reports_exact_open_offsets_and_missing_edges(self):
        # Read historical evidence, not a new game replay. Historical early-tap
        # rows have absent classifiers and therefore cannot satisfy the new gate.
        evidence=Path(__file__).resolve().parents[2]/'docs/evidence/deathmatch-transition-matrix-2026-12-20.json'
        data=json.loads(evidence.read_text(encoding='utf-8'))
        cases=[]
        for case in data['cases']:
            if case['version']!='raw-neogeo' or not case['pass']: continue
            cases.append({'version':'after','speed':case['speed'],'walk':len(cases),
                          'pass':True,'rows':[dict(zip(data['row_columns'], r)) for r in case['fight_rows']]})
        summary=runner.summarize(cases)['after']
        for speed, edge, pixels in (('standard','15->19',12),('turbo','19->17',28)):
            s=summary[speed]
            self.assertEqual(s['qualified'],27)
            self.assertEqual(len(s['missing']),37)
            self.assertEqual([(r['edge'],r['maxpx']) for r in s['raster_alerts']],[(edge,pixels)])
            self.assertTrue(s['unsafe_classifier_edges'])


if __name__=='__main__': unittest.main()

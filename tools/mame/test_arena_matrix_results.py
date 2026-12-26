#!/usr/bin/env python3
"""ROM-free validation of complete matrix evidence and regression semantics."""

import copy
import itertools
from pathlib import Path
import tempfile
import unittest

from test_arena_matrix import (SCHEMA, PROFILES, SPEEDS, STAGES, capture_names, collect_case, compare_reports,
                               indexed_cases, parse_marker, validate_case, verify_checkpoint_files)
from test_modes import scenario_result


TASK = ('neogeo', 'turbo', '17', 2300)


def log(*, peak=8, bad=0, measured=1021, samples=32000, reserved=0, bad_resumes=0,
        bad_a6=0, outside=0, foreground=0, traps=0, offscreen=0, reset=0, paired=False):
    raster_ok = not (reserved or bad_resumes or bad_a6 or reset)
    floor_ok = raster_ok and not (bad or outside) and measured >= 900
    decor_ok = not (foreground or traps)
    return [
        f'WHPR_DECOR_METRICS stage=17 speed=turbo active=1021 speed_frames=1021 foreground={foreground} '
        f'traps={traps} offscreen={offscreen} pool=82 raster_lines=30000 cage=20',
        f'WHPR_RESULT decor_17 {"PASS" if decor_ok else "FAIL"}',
        f'RASTER samples={samples} skipped=30 error_gt2=25 max_px={peak} bad_frames_gt8={bad} '
        f'a6_ne_108000={bad_a6} outside_table={outside} outside_table_writes={outside}',
        f'RASTER_VRAM next_address=100 next_data=100 bad_resumes={bad_resumes}',
        f'RASTER_TIMING timer_reload={"0301" if paired else "0180"} max_ack_to_write=646',
        f'RASTER_COVERAGE measured_frames={measured} unmeasured_samples=20',
        *( [f'RASTER_PAIRED rows={samples // 2}'] if paired else [] ),
        f'RASTER_PALETTE reserved_attr_writes={reserved}',
        f'RASTER_RESULT {"PASS" if raster_ok else "FAIL"} stage=17 reset={reset}',
        f'RASTER_FLOOR_RESULT {"PASS" if floor_ok else "FAIL"} stage=17 samples={samples} max_px={peak} '
        f'bad_frames_gt8={bad} outside_table_writes={outside} measured_frames={measured}',
    ]


def fixture(lines=None, *, omit_capture=None, returncode=0):
    if lines is None:
        lines = log()
    error = scenario_result('decor_17', lines, background_speed='turbo', packed_palettes=True)
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        (directory / 'decor_17.log').write_text('\n'.join(lines) + '\n')
        for name in capture_names('17') - {omit_capture}:
            (directory / name).write_bytes(name.encode())
        return collect_case(TASK, directory, {'returncode': returncode, 'error': None}, error)


def report(case):
    return dict(schema=SCHEMA, tasks=[list(TASK)], cases=[copy.deepcopy(case)], rom_zip_sha256='a' * 64,
                mame_version='0.276', mame_sha256='b' * 64, bios_sha256={'neogeo': 'c' * 64},
                probe_sha256={'test_modes.py': 'd' * 64})


class MatrixEvidenceTests(unittest.TestCase):
    def test_complete_clean_and_complete_existing_floor_failure(self):
        good = fixture()
        bad = fixture(log(peak=10, bad=1))
        self.assertTrue(good['complete'], good['integrity_errors'])
        self.assertEqual(good['status'], 'PASS')
        self.assertTrue(bad['complete'], bad['integrity_errors'])
        self.assertEqual(bad['status'], 'FAIL')
        self.assertEqual(bad['floor_metrics']['max_px'], 10)

    def test_missing_or_duplicate_markers_reject(self):
        lines = log()
        for i in range(len(lines)):
            with self.subTest(line=lines[i]):
                self.assertFalse(fixture(lines[:i] + lines[i + 1:])['complete'])
                self.assertFalse(fixture(lines + [lines[i]])['complete'])

    def test_marker_parser_rejects_bad_fields(self):
        for line in ['RASTER_PALETTE reserved_attr_writes=-1',
                     'RASTER_PALETTE reserved_attr_writes=0 reserved_attr_writes=0',
                     'RASTER_PALETTE reserved_attr_writes=0 unknown=0',
                     'RASTER_PALETTE reserved_attr_writes=', 'RASTER_PALETTE',
                     'RASTER_PALETTE writes=0']:
            self.assertIsNone(parse_marker([line], 'RASTER_PALETTE'))
        self.assertEqual(parse_marker(['RASTER_TIMING timer_reload=0301 max_ack_to_write=24'], 'RASTER_TIMING'),
                         {'timer_reload': '0301', 'max_ack_to_write': 24})

    def test_paired_coverage_requires_marker(self):
        lines = log(paired=True)
        self.assertTrue(fixture(lines)['complete'])
        self.assertFalse(fixture([x for x in lines if not x.startswith('RASTER_PAIRED ')])['complete'])
        self.assertFalse(fixture(lines + ['RASTER_PAIRED rows=1'])['complete'])

    def test_incomplete_execution_unobserved_frames_missing_capture(self):
        self.assertFalse(fixture(returncode=1)['complete'])
        self.assertFalse(fixture(log(measured=899))['complete'])
        self.assertFalse(fixture(omit_capture='decor_17-details_3.bin')['complete'])
        self.assertFalse(fixture(log() + ['[LUA ERROR] callback failed'])['complete'])

    def test_contradictory_summary_or_forged_complete_rejected(self):
        lines = log()
        bad = [x.replace('samples=32000', 'samples=31000') if x.startswith('RASTER samples=') else x for x in lines]
        self.assertFalse(fixture(bad)['complete'])
        case = fixture()
        case['markers'].pop('RASTER_VRAM')
        self.assertTrue(case['complete'])
        self.assertTrue(validate_case(case))
        with self.assertRaisesRegex(ValueError, 'Incomplete case'):
            indexed_cases(report(case))

    def test_missing_duplicate_unrequested_cases_even_on_both_sides(self):
        for mutate in (
                lambda r: r['cases'].clear(),
                lambda r: r['cases'].append(copy.deepcopy(r['cases'][0])),
                lambda r: r['tasks'].append(list(TASK)),
                lambda r: r['tasks'].append(['aes', 'turbo', '17', 2300]),
                lambda r: r['tasks'].clear()):
            value = report(fixture())
            mutate(value)
            with self.assertRaises(ValueError):
                compare_reports(value, value)

    def test_incomparable_fixtures_and_different_matrix_rejected(self):
        baseline = report(fixture())
        for field in ('mame_version', 'mame_sha256', 'bios_sha256', 'probe_sha256'):
            candidate = copy.deepcopy(baseline)
            candidate[field] = 'different'
            with self.assertRaisesRegex(ValueError, 'Fixture mismatch'):
                compare_reports(baseline, candidate)
        candidate = copy.deepcopy(baseline)
        candidate['tasks'][0][3] = 2360
        candidate['cases'][0]['start'] = 2360
        with self.assertRaisesRegex(ValueError, 'Requested matrix cases differ'):
            compare_reports(baseline, candidate)

    def test_existing_failure_unchanged_or_improved_not_new(self):
        old = report(fixture(log(peak=10, bad=2)))
        for new in (old, report(fixture(log(peak=9, bad=1))), report(fixture())):
            result = compare_reports(old, new)
            self.assertEqual(result['regressions'], 0)
            self.assertEqual(result['baseline_failures'], 1)
            self.assertFalse(result['full_default_matrix'])
        self.assertTrue(compare_reports(old, old)['rows'][0]['identical_diagnostics_and_captures'])

    def test_new_failure_and_increases_while_already_failing_are_regressions(self):
        clean = report(fixture())
        bad = report(fixture(log(peak=10, bad=1)))
        new = compare_reports(clean, bad)['rows'][0]
        self.assertIn('new_failure', new['flags'])
        self.assertIn('max_px_increase', new['flags'])
        self.assertIn('bad_frames_gt8_increase', new['flags'])
        more_bad = report(fixture(log(peak=12, bad=2)))
        worse = compare_reports(bad, more_bad)['rows'][0]
        self.assertNotIn('new_failure', worse['flags'])
        self.assertIn('max_px_increase', worse['flags'])
        self.assertIn('bad_frames_gt8_increase', worse['flags'])
        within_limit = compare_reports(report(fixture(log(peak=5))), clean)['rows'][0]
        self.assertIn('max_px_increase', within_limit['flags'])
        self.assertEqual(within_limit['status'], ['PASS', 'PASS'])

    def test_other_assertion_increases_cannot_hide_behind_existing_floor_fail(self):
        old = report(fixture(log(peak=10, bad=1)))
        for fields, flag in (({'bad_resumes': 1}, 'bad_resumes_increase'),
                             ({'reserved': 1}, 'reserved_attr_writes_increase'),
                             ({'bad_a6': 1}, 'a6_ne_108000_increase'),
                             ({'outside': 1}, 'outside_table_writes_increase'),
                             ({'foreground': 1}, 'foreground_increase'),
                             ({'traps': 1}, 'traps_increase'),
                             ({'offscreen': 1}, 'offscreen_increase'),
                             ({'reset': 1}, 'reset_increase'),
                             ({'measured': 1020}, 'measured_frames_decrease')):
            with self.subTest(fields=fields):
                new = fixture(log(peak=10, bad=1, **fields))
                self.assertTrue(new['complete'], new['integrity_errors'])
                self.assertIn(flag, compare_reports(old, report(new))['rows'][0]['flags'])

    def test_raster_latency_and_reload_regressions_even_with_equal_floor(self):
        old = report(fixture())
        raised = copy.deepcopy(old)
        raised['cases'][0]['markers']['RASTER_TIMING']['max_ack_to_write'] += 2
        row = compare_reports(old, raised)['rows'][0]
        self.assertIn('max_ack_to_write_increase', row['flags'])
        lowered = copy.deepcopy(old)
        lowered['cases'][0]['markers']['RASTER_TIMING']['max_ack_to_write'] -= 2
        self.assertEqual(compare_reports(old, lowered)['regressions'], 0)
        changed = report(fixture(log(paired=True)))
        self.assertIn('timer_reload_change', compare_reports(old, changed)['rows'][0]['flags'])

    def test_screenshots_diff_is_reported_not_assumed_corruption(self):
        baseline = report(fixture())
        candidate = copy.deepcopy(baseline)
        candidate['cases'][0]['captures']['decor_17-details_2.png'] = 'f' * 64
        result = compare_reports(baseline, candidate)
        self.assertEqual(result['regressions'], 0)
        self.assertEqual(result['rows'][0]['image_matches'], [2, 3])
        self.assertFalse(result['rows'][0]['identical_diagnostics_and_captures'])
        self.assertEqual(result['image_changed_cases'],1)
        self.assertEqual(result['image_changes'],1)
        self.assertEqual(result['rows'][0]['image_changes'][0]['capture'],'decor_17-details_2.png')
        self.assertIn('changed PNGs require independent visual review',result['strict_visual_release']['failures'])
        self.assertFalse(result['strict_visual_release']['pass'])

    def test_strict_release_positive_full_default_matrix_and_png_negative(self):
        base=report(fixture())
        tasks=list(itertools.product(PROFILES,SPEEDS,STAGES,[2300]))
        base['tasks']=[list(t) for t in tasks]
        base['bios_sha256']={p:'c'*64 for p in PROFILES}
        base['cases']=[]
        for system,speed,stage,start in tasks:
            c=fixture()
            c.update(system=system,bios=PROFILES[system],speed=speed,stage=stage,start=start,
                     captures={name:'1'*64 for name in capture_names(stage)})
            if stage=='1c':c['decor_metrics']['cage']=1021
            base['cases'].append(c)
        self.assertTrue(compare_reports(base,base)['strict_visual_release']['pass'])
        changed=copy.deepcopy(base)
        name='decor_'+changed['cases'][0]['stage']+'-details_1.png'
        changed['cases'][0]['captures'][name]='2'*64
        result=compare_reports(base,changed)
        self.assertEqual(result['regressions'],0)
        self.assertFalse(result['strict_visual_release']['pass'])

    def test_changed_vram_checkpoint_blocks_strict_release_even_with_identical_pngs(self):
        old=report(fixture())
        new=copy.deepcopy(old)
        new['cases'][0]['captures']['decor_17-details_2.bin']='f'*64
        result=compare_reports(old,new)
        self.assertEqual(result['image_changes'],0)
        self.assertEqual(result['vram_changes'],1)
        self.assertIn('changed VRAM checkpoints require independent visual review',result['strict_visual_release']['failures'])

    def test_strict_cli_requires_unchanged_files_not_just_report_hashes(self):
        value=report(fixture())
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)/'neogeo_turbo_17_2300'
            directory.mkdir()
            for filename in capture_names('17'):
                (directory/filename).write_bytes(filename.encode())
            verify_checkpoint_files(tmp,value)
            file=directory/'decor_17-details_2.png'
            file.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'Missing or changed checkpoint file'):
                verify_checkpoint_files(tmp,value)
            file.unlink()
            with self.assertRaisesRegex(ValueError,'Missing or changed checkpoint file'):
                verify_checkpoint_files(tmp,value)

    def test_strict_release_rejects_partial_or_existing_fault_even_if_no_regression(self):
        clean=report(fixture())
        same=compare_reports(clean,clean)
        self.assertEqual(same['regressions'],0)
        self.assertIn('full 32-case default matrix missing',same['strict_visual_release']['failures'])
        bad=report(fixture(log(peak=10,bad=1)))
        same_bad=compare_reports(bad,bad)
        self.assertEqual(same_bad['regressions'],0)
        self.assertIn('candidate arena assertions failed',same_bad['strict_visual_release']['failures'])
        self.assertFalse(same_bad['strict_visual_release']['pass'])


if __name__ == '__main__':
    unittest.main()

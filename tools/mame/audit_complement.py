#!/usr/bin/env python3
"""Revalidate saved complementary outcome cells; never starts MAME.

Two exact 152/76 task grids qualify the additional Time Over and stage-16
saw-trap WIN routes. A pre-selection MAME IN5 startup fault can be qualified
only by two separate, unchanged-input, one-cell successful replays.
"""

import argparse
import itertools
import json
from collections import Counter
from pathlib import Path

import test_timeout_win as timeout_win
import test_trap_win as trap_win


def load_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def task_of(row, kind):
    keys = ('profile', 'fighter', 'side', 'mode', 'outcome') if kind == 'timeout' else (
        'profile', 'fighter', 'side')
    return tuple(row[key] for key in keys)


def case_path(directory, task, kind):
    return directory / (timeout_win.task_name(task) if kind == 'timeout' else trap_win.name(task))


def examine_case(directory, row, kind, *, allow_startup_failure):
    task = task_of(row, kind)
    path = case_path(directory, task, kind)
    assert load_json(path / 'case.json') == row, (path, 'summary/case mismatch')
    log_path = path / 'mame.log'
    assert timeout_win.sha(log_path) == row['log_sha256'], (path, 'changed log')
    lines = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
    errors, observed = (timeout_win.validate_log(task, lines, row['mame_returncode'])
                        if kind == 'timeout' else trap_win.validate(task, lines, row['mame_returncode']))
    assert row['errors'] == errors and row['observed'] == observed, (path, 'saved verdict changed')
    if row['status'] == 'PASS':
        assert not errors and observed is not None, (path, 'invalid PASS')
        if kind == 'timeout':
            side, mode = task[2], task[3]
            expected = (7, 3, side) if mode == 'normal' else (5, 2, 3)
            assert (observed['result'], observed['phase'], observed['players']) == expected, (
                path, 'wrong final native winner state')
        else:
            assert observed['loser'] == 3-task[2] and observed['post'], (path, 'wrong trap loser')
        return 'PASS'
    assert allow_startup_failure, (path, 'failure disallowed')
    assert row['status'] == 'FAIL' and row['mame_returncode'] == 3 and observed is None, (
        path, 'not a pre-selection startup failure')
    assert any("Fatal error: Attempted to map non-existent port 'IN5'" in line for line in lines), (
        path, 'unknown startup error')
    assert not any(line.startswith('MATRIX_') for line in lines), (path, 'gameplay began before failure')
    return 'STARTUP_IN5'


def audit_grid(directory, kind, *, full):
    manifest = load_json(directory / 'manifest.json')
    summary = load_json(directory / 'summary.json')
    assert summary['manifest'] == manifest, (kind, 'manifest mismatch')
    assert manifest['schema'] == 1, (kind, 'schema')
    expected = list(itertools.product(timeout_win.PROFILES, timeout_win.FIGHTERS,
                                      timeout_win.SIDES, timeout_win.MODES, timeout_win.OUTCOMES)) \
        if kind == 'timeout' else list(itertools.product(trap_win.PROFILES,
                                                        trap_win.FIGHTERS, trap_win.SIDES))
    tasks = [tuple(row) for row in manifest['tasks']]
    if full:
        assert tasks == expected, (kind, 'not the exact complete grid')
    else:
        assert len(tasks) == len(set(tasks)) and set(tasks) <= set(expected), (kind, 'bad pilot grid')
    assert manifest['selected_cells'] == len(tasks), (kind, 'selected count')
    full_count = timeout_win.FULL_TIMEOUT_WIN if kind == 'timeout' else trap_win.FULL_TRAP_WIN
    assert full_count == len(expected), (kind, 'denominator')
    assert (manifest['full_timeout_win_cells'] if kind == 'timeout' else manifest['full_trap_win_cells']) == full_count
    assert manifest['program_sha1'] == list(timeout_win.RELEASE_PROGRAM), (kind, 'wrong P1/P2')
    assert summary['completed'] == len(summary['cases']), (kind, 'completed count')
    assert summary['passed'] == sum(row['status'] == 'PASS' for row in summary['cases']), (
        kind, 'pass count')
    assert len(summary['cases']) == len(tasks), (kind, 'missing case')
    outcomes = {}
    for row in summary['cases']:
        task = task_of(row, kind)
        assert task in tasks and task not in outcomes, (kind, 'wrong/duplicate task', task)
        outcomes[task] = examine_case(directory, row, kind, allow_startup_failure=True)
    assert set(outcomes) == set(tasks), (kind, 'missing tasks')
    return manifest, outcomes


def audit_retest(directory, original_manifest, original_task, kind):
    manifest = load_json(directory / 'manifest.json')
    assert manifest['tasks'] == [list(original_task)] and manifest['selected_cells'] == 1, (
        directory, 'not the failed one-cell replay')
    for key in ('program_sha1', 'rom_zip_sha256', 'xml_sha256', 'mame_sha256',
                'mame_version', 'bios_sha256', 'probe_sha256'):
        assert manifest[key] == original_manifest[key], (directory, 'retest input changed', key)
    summary = load_json(directory / 'summary.json')
    assert summary['manifest'] == manifest and summary['completed'] == summary['passed'] == 1
    assert len(summary['cases']) == 1 and task_of(summary['cases'][0], kind) == original_task
    assert examine_case(directory, summary['cases'][0], kind, allow_startup_failure=False) == 'PASS'
    return {'directory': str(directory), 'task': list(original_task),
            'log_sha256': summary['cases'][0]['log_sha256']}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('timeout_dir', type=Path)
    cli.add_argument('trap_dir', type=Path)
    cli.add_argument('--base-evidence', type=Path,
                     default=Path('docs/evidence/combat-outcome-final-2026-12-20.json'))
    cli.add_argument('--timeout-retest', action='append', type=Path)
    cli.add_argument('--trap-retest', action='append', type=Path)
    cli.add_argument('--partial', action='store_true', help='audit selected pilot tasks, without 912 claim')
    cli.add_argument('--report', type=Path)
    args = cli.parse_args()
    ordinary_manifest, ordinary = audit_grid(args.timeout_dir, 'timeout', full=not args.partial)
    trap_manifest, trap = audit_grid(args.trap_dir, 'trap', full=not args.partial)
    for key in ('program_sha1', 'rom_zip_sha256', 'xml_sha256', 'mame_sha256',
                'mame_version', 'bios_sha256'):
        assert ordinary_manifest[key] == trap_manifest[key], ('grids use different inputs', key)
    retests = []
    for kind, manifest, outcomes, paths in (
            ('timeout', ordinary_manifest, ordinary, args.timeout_retest or []),
            ('trap', trap_manifest, trap, args.trap_retest or [])):
        failures = {task for task, status in outcomes.items() if status != 'PASS'}
        assert len(paths) == len(set(path.resolve() for path in paths)), (kind, 'duplicate retest path')
        counts = Counter()
        for directory in paths:
            task = tuple(load_json(directory/'manifest.json')['tasks'][0])
            assert task in failures, (directory, 'retest not a startup failure')
            retests.append(dict(kind=kind, **audit_retest(directory, manifest, task, kind)))
            counts[task] += 1
        assert all(counts[task] == 2 for task in failures) and set(counts) == failures, (
            kind, 'each IN5 startup fault needs two unchanged-input PASS replays', failures, counts)
    ordinary_qualified = sum(status == 'PASS' for status in ordinary.values()) + sum(
        status == 'STARTUP_IN5' for status in ordinary.values())
    trap_qualified = sum(status == 'PASS' for status in trap.values()) + sum(
        status == 'STARTUP_IN5' for status in trap.values())
    base = load_json(args.base_evidence)
    assert base['qualified_result_cells']['total'] == 684, 'original qualified baseline is not 684'
    assert base['candidate_program_sha1'] == list(timeout_win.RELEASE_PROGRAM), (
        'baseline and complement ROM program differ')
    report = {'schema': 1, 'partial_pilot': args.partial,
              'scope': 'two-direction Time Over and saw-trap cause results; one trap stage/opponent',
              'program_sha1': ordinary_manifest['program_sha1'],
              'rom_zip_sha256': ordinary_manifest['rom_zip_sha256'],
              'xml_sha256': ordinary_manifest['xml_sha256'],
              'mame_sha256': ordinary_manifest['mame_sha256'],
              'baseline_evidence_sha256': timeout_win.sha(args.base_evidence),
              'baseline_qualified': 684, 'timeout_win': {'required': 152, 'selected': len(ordinary),
                  'manifest_sha256': timeout_win.sha(args.timeout_dir/'manifest.json'),
                  'summary_sha256': timeout_win.sha(args.timeout_dir/'summary.json'),
                  'probe_sha256': ordinary_manifest['probe_sha256'],
                  'passed_first_attempt': sum(v == 'PASS' for v in ordinary.values()),
                  'startup_failures': [list(t) for t, v in ordinary.items() if v != 'PASS'],
                  'startup_failure_log_sha256': [
                      {'task': list(task), 'log_sha256': row['log_sha256'],
                       'mame_returncode': row['mame_returncode']}
                      for row in load_json(args.timeout_dir/'summary.json')['cases']
                      if (task := task_of(row, 'timeout')) in ordinary and ordinary[task] != 'PASS'],
                  'qualified': ordinary_qualified},
              'trap_win': {'required': 76, 'selected': len(trap),
                  'manifest_sha256': timeout_win.sha(args.trap_dir/'manifest.json'),
                  'summary_sha256': timeout_win.sha(args.trap_dir/'summary.json'),
                  'probe_sha256': trap_manifest['probe_sha256'],
                  'passed_first_attempt': sum(v == 'PASS' for v in trap.values()),
                  'startup_failures': [list(t) for t, v in trap.items() if v != 'PASS'],
                  'qualified': trap_qualified},
              'retests': retests,
              'qualified_two_direction_result_cells': 684 + ordinary_qualified + trap_qualified,
              'limits': ['accelerated fixture after 120 consecutive active combat frames',
                         'only one fixed opponent per selected fighter',
                         'saw trap only on Death Match stage 0x16',
                         'no natural match or complete campaign assertion']}
    if not args.partial:
        assert ordinary_qualified == 152 and trap_qualified == 76
        assert report['qualified_two_direction_result_cells'] == 912
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2, sort_keys=True)+'\n', encoding='utf-8')
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()

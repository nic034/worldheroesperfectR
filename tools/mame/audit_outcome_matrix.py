#!/usr/bin/env python3
"""Recheck saved MAME outcome logs and the final post-result states.

This reads the immutable per-cell evidence produced by test_outcome_matrix.py
and test_outcome_trap.py. It never starts MAME or changes a ROM.
"""

import argparse
import hashlib
import json
import zlib
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

import test_outcome_matrix as ordinary
import test_outcome_trap as trap


def audit(directory, kind, allow_partial):
    manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
    summary = json.loads((directory / 'summary.json').read_text(encoding='utf-8'))
    assert summary['manifest'] == manifest, (kind, 'summary manifest mismatch')
    tasks = [tuple(row) for row in manifest['tasks']]
    full_count = ordinary.FULL_NONTRAP if kind == 'ordinary' else trap.FULL_TRAP
    assert len(tasks) == full_count == manifest['selected_cells'], (kind, 'scope incomplete')
    assert len(tasks) == len(set(tasks)), (kind, 'duplicate task')
    rows = summary['cases']
    assert summary['completed'] == len(rows), (kind, 'completed count')
    assert summary['passed'] == sum(row['status'] == 'PASS' for row in rows), (kind, 'pass count')
    if not allow_partial:
        assert len(rows) == full_count, (kind, 'run incomplete', len(rows), full_count)
    phases = Counter()
    results = Counter()
    seen = set()
    startup_failures = []
    for row in rows:
        task = tuple(row[key] for key in (
            ('profile', 'fighter', 'side', 'mode', 'outcome')
            if kind == 'ordinary' else ('profile', 'fighter', 'side')))
        assert task in tasks and task not in seen, (kind, 'unexpected or duplicate case', task)
        seen.add(task)
        case_dir = directory / (ordinary.task_name(task) if kind == 'ordinary' else trap.name(task))
        assert row == json.loads((case_dir / 'case.json').read_text(encoding='utf-8')), (kind, 'case mismatch', task)
        log_file = case_dir / 'mame.log'
        assert row['log_sha256'] == ordinary.sha(log_file), (kind, 'changed log', task)
        lines = log_file.read_text(encoding='utf-8', errors='replace').splitlines()
        if row['status'] != 'PASS':
            assert (kind == 'ordinary' and row['mame_returncode'] == 3 and row['observed'] is None
                    and any("Fatal error: Attempted to map non-existent port 'IN5'" in line for line in lines)
                    and not any(line.startswith('MATRIX_') for line in lines)), (
                        kind, 'unqualified failed case', task, row['errors'])
            expected_errors, expected_observed = ordinary.validate_log(task, lines, row['mame_returncode'])
            assert row['errors'] == expected_errors and expected_observed is None, (
                kind, 'failed-case verdict changed', task)
            startup_failures.append(task)
            continue
        assert not row['errors'], (kind, 'PASS case has errors', task, row['errors'])
        errors, observed = (ordinary.validate_log(task, lines, row['mame_returncode'])
                            if kind == 'ordinary' else trap.validate(task, lines, row['mame_returncode']))
        assert not errors and observed == row['observed'], (kind, 'log verdict changed', task, errors)
        if kind == 'ordinary':
            profile, fighter, side, mode, outcome = task
            if mode == 'normal':
                expected = (2, 0, 3) if outcome == 'draw' else (3, 7, side if outcome == 'win' else 3-side)
            else:
                expected = (3, 7, 0) if outcome == 'draw' else (2, 5, 3)
            state = (observed['phase'], observed['result'], observed['players'])
            assert state == expected, (kind, 'unexpected final post-result state', task, state, expected)
            assert observed['phase'] != 0, (kind, 'final title/reset phase', task)
            phases[(mode, outcome, observed['phase'])] += 1
            results[(mode, outcome, observed['result'])] += 1
        else:
            assert observed['post'] and observed['loser'] == task[2], (kind, 'trap post/loser', task)
            final = trap.one(lines, 'MATRIX_TRAP_RESULT ', trap.RESULT)
            state = (int(final[14]), int(final[15]))
            assert state == (2, 5), (kind, 'unexpected trap post-result state', task, state)
            phases[('dm', 'trap', state[0])] += 1
            results[('dm', 'trap', state[1])] += 1
    if not allow_partial:
        assert seen == set(tasks), (kind, 'missing cells', len(set(tasks) - seen))
    return {'scope': kind, 'completed': len(rows), 'required': full_count,
            'passed': summary['passed'], 'startup_failure_tasks': [list(t) for t in startup_failures],
            'final_phases': {str(k): v for k, v in sorted(phases.items())},
            'final_results': {str(k): v for k, v in sorted(results.items())},
            'rom_zip_sha256': manifest['rom_zip_sha256'],
            'program_sha1': manifest['program_sha1'],
            'xml_sha256': manifest['xml_sha256'],
            'mame_sha256': manifest['mame_sha256'],
            'mame_version': manifest['mame_version'],
            'bios_sha256': manifest['bios_sha256'],
            'probe_sha256': manifest['probe_sha256']}


def transfer(base_rom, candidate_rom, prior_sha):
    old_zip = base_rom / 'whpdm.zip'
    new_zip = candidate_rom / 'whpdm.zip'
    assert ordinary.sha(old_zip) == prior_sha, 'source ZIP does not match the matrix manifest'
    with ZipFile(old_zip) as old, ZipFile(new_zip) as new:
        names = set(old.namelist())
        assert names == set(new.namelist()) and len(names) == 24, 'chip set changed'
        changed = []
        for name in sorted(names):
            a, b = old.read(name), new.read(name)
            assert len(a) == len(b), ('chip size changed', name)
            if a != b:
                changed.append(name)
                assert name == 'whpr-p2.p2', ('other chip changed', name)
                offsets = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
                assert offsets == list(range(0x3f9796, 0x3f979c)), ('P2 changed beyond bank 4', offsets[:20])
                new_p2_sha1 = hashlib.sha1(b).hexdigest()
                new_p2_crc = f'{zlib.crc32(b):08x}'
                old_p2_sha1 = hashlib.sha1(a).hexdigest()
                old_p2_crc = f'{zlib.crc32(a):08x}'
        assert changed == ['whpr-p2.p2'], ('expected one P2 change', changed)
    old_xml = (base_rom / 'neogeo.xml').read_text(encoding='utf-8')
    new_xml = (candidate_rom / 'neogeo.xml').read_text(encoding='utf-8')
    assert old_p2_sha1 in old_xml and old_p2_crc in old_xml, 'base XML lacks P2 checksums'
    assert new_p2_sha1 in new_xml and new_p2_crc in new_xml, 'candidate XML lacks P2 checksums'
    assert old_xml.replace(old_p2_sha1, new_p2_sha1).replace(old_p2_crc, new_p2_crc) == new_xml, (
        'software-list XML changed beyond P2 checksums')
    return {'chip_count': 24, 'changed_chip': 'whpr-p2.p2',
            'changed_p2_raw_offsets': ['0x3f9796', '0x3f9797', '0x3f9798',
                                       '0x3f9799', '0x3f979a', '0x3f979b'],
            'candidate_zip_sha256': ordinary.sha(new_zip),
            'candidate_p2_sha1': new_p2_sha1,
            'candidate_xml_sha256': ordinary.sha(candidate_rom / 'neogeo.xml')}


def audit_retest(directory, original_manifest, failed_tasks):
    manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
    summary = json.loads((directory / 'summary.json').read_text(encoding='utf-8'))
    assert summary['manifest'] == manifest, ('retest manifest mismatch', directory)
    assert len(manifest['tasks']) == manifest['selected_cells'] == 1, ('retest must select one cell', directory)
    task = tuple(manifest['tasks'][0])
    assert task in failed_tasks, ('retest is not a failed cell', directory, task)
    for key in ('program_sha1', 'rom_zip_sha256', 'xml_sha256', 'mame_sha256',
                'mame_version', 'bios_sha256', 'probe_sha256'):
        assert manifest[key] == original_manifest[key], ('retest input/probe changed', directory, key)
    assert summary['completed'] == summary['passed'] == len(summary['cases']) == 1, (
        'retest did not pass exactly one cell', directory)
    row = summary['cases'][0]
    assert tuple(row[key] for key in ('profile', 'fighter', 'side', 'mode', 'outcome')) == task, (
        'retest row describes another cell', directory)
    assert row['status'] == 'PASS' and not row['errors'], ('retest failed', directory, row['errors'])
    case_dir = directory / ordinary.task_name(task)
    assert row == json.loads((case_dir / 'case.json').read_text(encoding='utf-8')), (
        'retest case mismatch', directory)
    log_file = case_dir / 'mame.log'
    assert row['log_sha256'] == ordinary.sha(log_file), ('retest log changed', directory)
    errors, observed = ordinary.validate_log(task, log_file.read_text(errors='replace').splitlines(),
                                             row['mame_returncode'])
    assert not errors and observed == row['observed'], ('retest verdict changed', directory, errors)
    side, mode, outcome = task[2:]
    if mode == 'normal':
        expected = (2, 0, 3) if outcome == 'draw' else (3, 7, side if outcome == 'win' else 3-side)
    else:
        expected = (3, 7, 0) if outcome == 'draw' else (2, 5, 3)
    assert (observed['phase'], observed['result'], observed['players']) == expected, (
        'retest final state wrong', directory)
    return task, {'task': list(task), 'directory': str(directory), 'log_sha256': row['log_sha256'],
                  'final_phase': observed['phase'], 'final_result': observed['result']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ordinary_dir', type=Path)
    parser.add_argument('trap_dir', type=Path)
    parser.add_argument('--allow-partial', action='store_true')
    parser.add_argument('--ordinary-retest', action='append', type=Path,
                        help='one-cell, unchanged-input replay of a recorded pre-selection MAME failure')
    parser.add_argument('--base-rom', type=Path, help='ROM directory used by the matrix')
    parser.add_argument('--candidate-rom', type=Path, help='final ROM directory for bank-4 transfer proof')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    report = {'ordinary': audit(args.ordinary_dir, 'ordinary', args.allow_partial),
              'trap': audit(args.trap_dir, 'trap', args.allow_partial)}
    assert report['ordinary']['rom_zip_sha256'] == report['trap']['rom_zip_sha256'], (
        'matrices used different ROMs')
    failed = {tuple(task) for task in report['ordinary']['startup_failure_tasks']}
    original_manifest = json.loads((args.ordinary_dir / 'manifest.json').read_text(encoding='utf-8'))
    retest_paths = args.ordinary_retest or []
    assert len({path.resolve() for path in retest_paths}) == len(retest_paths), 'duplicate retest directory'
    retests = [audit_retest(path, original_manifest, failed) for path in retest_paths]
    counts = Counter(task for task, _ in retests)
    if not args.allow_partial or retests:
        assert (all(counts[task] == 2 for task in failed) and set(counts) == failed), (
            'each pre-selection MAME failure needs two unchanged-input PASS replays', failed, counts)
    report['ordinary']['retests'] = [entry for _, entry in retests]
    report['ordinary']['qualified'] = report['ordinary']['passed'] + sum(counts[task] == 2 for task in failed)
    if not args.allow_partial:
        assert report['ordinary']['qualified'] == ordinary.FULL_NONTRAP, 'ordinary cells not fully qualified'
        assert report['trap']['passed'] == trap.FULL_TRAP, 'trap cells not fully qualified'
    if args.base_rom or args.candidate_rom:
        if not (args.base_rom and args.candidate_rom):
            parser.error('--base-rom and --candidate-rom must be supplied together')
        report['transfer'] = transfer(args.base_rom, args.candidate_rom,
                                      report['ordinary']['rom_zip_sha256'])
    output = json.dumps(report, indent=2, sort_keys=True) + '\n'
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(output, encoding='utf-8')
    print(output, end='')


if __name__ == '__main__':
    main()

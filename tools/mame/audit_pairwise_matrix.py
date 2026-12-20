#!/usr/bin/env python3
"""Revalidate saved 19×19 Normal/Death Match pair-entry MAME evidence.

This reads the source snapshot, per-cell log and hardware trace for every
cell. It never launches MAME and never embeds ROM or image bytes in its report.
"""

import argparse
from collections import Counter, defaultdict
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
from types import SimpleNamespace

from hardware_bench import BASE_COVERAGE, validate_trace


FINAL_P1 = 'c883ff8a8e0a0e1b09b658ebcc1339e668376731'
FINAL_P2 = 'd242ef038acb29d8e8612ccccdeb686529bf95e2'


def sha(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            value.update(chunk)
    return value.hexdigest()


def load_saved_probe(directory, manifest):
    saved = directory/'sources-at-start'
    for name, digest in manifest['sources'].items():
        assert sha(saved/name) == digest, ('saved source mismatch', directory, name)
    assert sha(Path(__file__).parent/'hardware_bench.py') == manifest['sources']['hardware_bench.py'], (
        'current hardware validator differs from saved source', directory)
    source = saved/'test_pairwise_fights.py'
    spec = importlib.util.spec_from_file_location('pairwise_saved_'+directory.name.replace('-', '_'), source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def audit_grid(directory, mode, policy):
    manifest = json.loads((directory/'manifest.json').read_text(encoding='utf-8'))
    summary = json.loads((directory/'summary.json').read_text(encoding='utf-8'))
    assert manifest['schema'] == 1 and summary['manifest'] == manifest, ('manifest mismatch', mode)
    assert manifest.get('profile_policy', 'balanced') == policy, ('profile policy mismatch', mode, policy)
    assert manifest['program_sha1'] == [FINAL_P1, FINAL_P2], ('wrong program', mode)
    assert summary.get('runtime_integrity') == {
        'mame_launcher_and_inner_elf': True, 'staged_assets': True}, ('runtime integrity', mode)
    assert manifest['mame_version'].startswith('0.276'), ('MAME version', mode)
    assert manifest['mame_identity']['inner_sha256'] == sha(manifest['mame_identity']['inner_path']), (
        'MAME ELF changed', mode)
    assert manifest['mame_identity']['launcher_sha256'] == sha(manifest['mame_identity']['launcher_path']), (
        'MAME launcher changed', mode)
    for name, digest in manifest['assets'].items():
        assert sha(directory/'assets'/name) == digest, ('staged asset changed', mode, name)
    saved = load_saved_probe(directory, manifest)
    tasks = [tuple(row) for row in manifest['tasks']]
    expected = saved.matrix_tasks(SimpleNamespace(profile=None, p1=None, p2=None,
                                                  mode=[mode], invert_balanced=policy == 'inverted'))
    assert tasks == expected and len(tasks) == len(set(tasks)) == 361, ('scope or balance', mode)
    rows = summary['cases']
    assert summary['completed'] == len(rows) == 361, ('incomplete grid', mode)
    assert summary['passed'] == sum(row['status'] == 'PASS' for row in rows), ('pass counter', mode)
    by_task = {}
    cells, failures = [], []
    raw_status, stages, hardware_events, review_events = Counter(), Counter(), Counter(), Counter()
    for row in rows:
        task = tuple(row[key] for key in ('profile', 'p1', 'p2', 'mode'))
        assert task in tasks and task not in by_task, ('unknown or duplicate cell', mode, task)
        by_task[task] = row
        case_dir = directory/saved.task_name(task)
        assert row == json.loads((case_dir/'case.json').read_text(encoding='utf-8')), (
            'summary/case mismatch', task)
        log, trace = case_dir/'mame.log', case_dir/'trace.jsonl'
        assert row['log_sha256'] == sha(log) and row['trace_sha256'] == sha(trace), (
            'log or trace changed', task)
        lines = log.read_text(encoding='utf-8', errors='replace').splitlines()
        errors, observed = saved.validate_log(task, lines, row['mame_returncode'])
        hardware = validate_trace(trace, session=row['session'], case=saved.task_name(task),
                                  profile=task[0], required=BASE_COVERAGE, min_frames=180,
                                  returncode=row['mame_returncode'])
        hw_errors, known = saved.validate_hardware(hardware, observed)
        assert hardware == row['hardware'] and known == row['known_hardware_violations'], (
            'hardware trace disagrees', task, hw_errors)
        if row['status'] != 'PASS':
            assert row['status'] == 'FAIL' and row['mame_returncode'] in (3, -11), (
                'unexpected red case', task, row['errors'])
            assert any("Fatal error: Attempted to map non-existent port 'IN5'" in line for line in lines), (
                'red case lacks exact IN5 startup signature', task)
            assert not any(line.startswith('PAIR_') for line in lines), (
                'red case entered scenario before fatal', task)
            assert observed == row['observed'] == {'fight': None, 'result': None}, (
                'red case has combat evidence', task)
            assert row['errors'] == errors + hw_errors and hardware['status'] == 'INCOMPLETE', (
                'red case verdict differs from saved evidence', task)
            failures.append(dict(task=list(task), path=str(case_dir),
                                 returncode=row['mame_returncode'],
                                 case_sha256=sha(case_dir/'case.json'),
                                 log_sha256=row['log_sha256'], trace_sha256=row['trace_sha256']))
            raw_status[hardware['status']] += 1
            cells.append(dict(profile=task[0], p1=task[1], p2=task[2], mode=mode,
                              status='FAIL_MAME_STARTUP_IN5', stage=None, consecutive_frames=0,
                              hardware_contract_status=hardware['status'],
                              log_sha256=row['log_sha256'], trace_sha256=row['trace_sha256']))
            continue
        assert not row['errors'] and not errors and observed == row['observed'], (
            'native log disagrees', task, errors)
        assert not hw_errors, ('scoped hardware verdict changed', task, hw_errors)
        counts = hardware['counts']
        assert (counts['cpu_exceptions'] == counts['resets'] ==
                counts['bank_window_mismatches'] == counts['fixed_window_mismatches'] == 0), (
            'CPU/reset/window fault', task)
        assert hardware['status'] == 'FAIL' and known == ['BANK_BYTE', 'BANK_PORT_ALIAS'], (
            'unqualified inherited hardware status', task)
        raw_status[hardware['status']] += 1
        hardware_events.update(hardware['event_counts'])
        review_events.update({code: hardware['event_counts'][code] for code in hardware['review']})
        stages[(task[0], observed['fight']['stage'])] += 1
        cells.append(dict(profile=task[0], p1=task[1], p2=task[2], mode=mode,
                          status='PASS', stage=observed['fight']['stage'],
                          consecutive_frames=observed['result']['consecutive'],
                          cpu_exceptions=counts['cpu_exceptions'], resets=counts['resets'],
                          bank_window_mismatches=counts['bank_window_mismatches'],
                          fixed_window_mismatches=counts['fixed_window_mismatches'],
                          hardware_contract_status=hardware['status'],
                          known_hardware_violations=known,
                          hardware_review_codes=hardware['review'],
                          log_sha256=row['log_sha256'], trace_sha256=row['trace_sha256']))
    assert set(by_task) == set(tasks), ('missing cells', mode)
    cells.sort(key=lambda c: (c['p1'], c['p2']))
    return dict(mode=mode, profile_policy=policy, completed=361, passed=summary['passed'],
                initial_failures=failures,
                profile_counts=dict(sorted(Counter(task[0] for task in tasks).items())),
                first_attempt_stage_counts={str(key): value for key, value in sorted(stages.items())},
                no_stage_startup_failures=len(failures),
                raw_hardware_status=dict(raw_status),
                first_attempt_hardware_event_counts=dict(hardware_events),
                first_attempt_hardware_review_event_counts=dict(review_events),
                manifest_sha256=sha(directory/'manifest.json'),
                rom_zip_sha256=manifest['assets']['whpdm.zip'],
                xml_sha256=manifest['assets']['neogeo.xml'],
                bios_sha256={key: manifest['assets'][key] for key in ('aes.zip', 'neogeo.zip')},
                program_sha1=manifest['program_sha1'],
                mame_identity=manifest['mame_identity'],
                probe_sha256=manifest['sources'],
                local_evidence_directory=str(directory), cells=cells)


def audit_retest(directory, original_grid, task):
    original_dir = Path(original_grid['local_evidence_directory'])
    original_manifest = json.loads((original_dir/'manifest.json').read_text(encoding='utf-8'))
    manifest = json.loads((directory/'manifest.json').read_text(encoding='utf-8'))
    summary = json.loads((directory/'summary.json').read_text(encoding='utf-8'))
    assert manifest['tasks'] == [list(task)] and summary['manifest'] == manifest, (
        'retest must contain the one failed key', directory)
    for key in ('assets', 'program_sha1', 'mame_identity', 'mame_version', 'sources',
                'profile_policy', 'timeout'):
        assert manifest.get(key) == original_manifest.get(key), ('retest input changed', directory, key)
    for name, digest in manifest['assets'].items():
        assert sha(directory/'assets'/name) == digest, (
            'retest staged asset changed', directory, name)
    assert summary.get('runtime_integrity') == {
        'mame_launcher_and_inner_elf': True, 'staged_assets': True}, ('retest runtime integrity', directory)
    assert summary['completed'] == len(summary['cases']) == 1, ('retest task count', directory)
    assert summary['passed'] == int(summary['cases'][0]['status'] == 'PASS'), ('retest pass counter', directory)
    saved = load_saved_probe(original_dir, original_manifest)
    row = summary['cases'][0]
    assert tuple(row[key] for key in ('profile', 'p1', 'p2', 'mode')) == task, (
        'retest row changed key', directory)
    case_dir = directory/saved.task_name(task)
    assert row == json.loads((case_dir/'case.json').read_text(encoding='utf-8')), (
        'retest summary/case mismatch', directory)
    log, trace = case_dir/'mame.log', case_dir/'trace.jsonl'
    assert row['log_sha256'] == sha(log) and row['trace_sha256'] == sha(trace), (
        'retest evidence changed', directory)
    lines = log.read_text(encoding='utf-8', errors='replace').splitlines()
    errors, observed = saved.validate_log(task, lines, row['mame_returncode'])
    hardware = validate_trace(trace, session=row['session'], case=saved.task_name(task),
                              profile=task[0], required=BASE_COVERAGE, min_frames=180,
                              returncode=row['mame_returncode'])
    hw_errors, known = saved.validate_hardware(hardware, observed)
    assert observed == row['observed'] and hardware == row['hardware'], (
        'retest log or trace verdict changed', directory, errors, hw_errors)
    assert known == row['known_hardware_violations'], ('retest inherited signature changed', directory)
    if row['status'] == 'PASS':
        assert not row['errors'] and not errors and not hw_errors, ('retest PASS evidence changed', directory)
        status = 'PASS'
    else:
        assert row['status'] == 'FAIL' and row['mame_returncode'] in (3,-11), (
            'retest unexpected red case', directory)
        assert any("Fatal error: Attempted to map non-existent port 'IN5'" in line for line in lines), (
            'retest red case lacks exact IN5 signature', directory)
        assert not any(line.startswith('PAIR_') for line in lines), (
            'retest entered scenario before fatal', directory)
        assert observed == {'fight': None, 'result': None} and hardware['status'] == 'INCOMPLETE', (
            'retest red case has combat or complete trace', directory)
        assert row['errors'] == errors + hw_errors, ('retest red verdict changed', directory)
        status = 'FAIL_MAME_STARTUP_IN5'
    return dict(task=list(task), directory=str(directory), session=row['session'], status=status,
                case_sha256=sha(case_dir/'case.json'), log_sha256=row['log_sha256'],
                trace_sha256=row['trace_sha256'], hardware_contract_status=hardware['status'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('normal_dir', type=Path)
    parser.add_argument('dm_dir', type=Path)
    parser.add_argument('--normal-inverted', type=Path)
    parser.add_argument('--dm-inverted', type=Path)
    parser.add_argument('--retest', action='append', type=Path,
                        help='one-cell unchanged-input replay of an original IN5 startup failure; two per cell')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    if bool(args.normal_inverted) != bool(args.dm_inverted):
        parser.error('both inverted mode grids are required together')
    grids = [audit_grid(args.normal_dir.resolve(), 'normal', 'balanced'),
             audit_grid(args.dm_dir.resolve(), 'dm', 'balanced')]
    if args.normal_inverted:
        grids.extend((audit_grid(args.normal_inverted.resolve(), 'normal', 'inverted'),
                      audit_grid(args.dm_inverted.resolve(), 'dm', 'inverted')))
    normal = grids[0]
    for grid in grids[1:]:
        for key in ('rom_zip_sha256', 'xml_sha256', 'bios_sha256', 'program_sha1',
                    'mame_identity'):
            assert normal[key] == grid[key], ('grids used different media or MAME', key)
    assert grids[0]['probe_sha256'] == grids[1]['probe_sha256'], 'balanced modes used different probes'
    if len(grids) == 4:
        assert grids[2]['probe_sha256'] == grids[3]['probe_sha256'], 'inverted modes used different probes'
        for source in normal['probe_sha256']:
            if source != 'test_pairwise_fights.py':
                assert normal['probe_sha256'][source] == grids[2]['probe_sha256'][source], (
                    'inverted probe changed beyond task selection', source)
    keys = [(cell['profile'], cell['p1'], cell['p2'], cell['mode'])
            for grid in grids for cell in grid['cells']]
    assert len(keys) == len(set(keys)) == 361*len(grids), 'duplicated pairwise cell'
    if len(grids) == 4:
        assert set(keys) == set(itertools.product(('aes:unibios40', 'neogeo:euro'),
                                                  range(1,20), range(1,20), ('normal', 'dm'))), (
            'strict 1444-cell platform coverage incomplete')
    profile_counts = dict(sorted(Counter(key[0] for key in keys).items()))
    mode_counts = dict(sorted(Counter(key[3] for key in keys).items()))
    failed = {tuple(entry['task']): (grid, entry)
              for grid in grids for entry in grid['initial_failures']}
    assert len(failed) == sum(len(grid['initial_failures']) for grid in grids), 'duplicate failed key'
    retest_paths = [path.resolve() for path in args.retest or []]
    assert len(retest_paths) == len(set(retest_paths)), 'duplicate retest directory'
    if retest_paths:
        parents = {path.parent for path in retest_paths}
        assert len(parents) == 1, 'retests must share one evidence root'
        discovered = {path.resolve() for path in next(iter(parents)).glob('retest-*') if path.is_dir()}
        assert discovered == set(retest_paths), ('a saved retest directory was omitted',
                                                sorted(map(str, discovered - set(retest_paths))))
    retests = defaultdict(list)
    for path in retest_paths:
        manifest = json.loads((path/'manifest.json').read_text(encoding='utf-8'))
        assert len(manifest['tasks']) == 1, ('retest task count', path)
        task = tuple(manifest['tasks'][0])
        assert task in failed, ('retest does not match an original IN5 failure', path, task)
        retests[task].append(audit_retest(path, failed[task][0], task))
    for task in failed:
        assert sum(entry['status'] == 'PASS' for entry in retests[task]) == 2, (
            'two isolated PASS replays required', task, [entry['status'] for entry in retests[task]])
        assert len({entry['session'] for entry in retests[task]}) == len(retests[task]), (
            'retest sessions were not independent', task)
    for grid in grids:
        for cell in grid['cells']:
            key = (cell['profile'], cell['p1'], cell['p2'], cell['mode'])
            if key in failed:
                cell['qualification'] = 'TWO_IDENTICAL_INPUT_PASS_REPLAYS'
                cell['retests'] = retests[key]
            else:
                cell['qualification'] = 'FIRST_ATTEMPT_PASS'
    first_passed = sum(grid['passed'] for grid in grids)
    assert first_passed + len(failed) == len(keys), 'first-attempt count mismatch'
    original_failures = [entry for grid in grids for entry in grid['initial_failures']]
    all_retests = [entry for task in sorted(retests) for entry in retests[task]]
    first_attempt_stages = Counter()
    review_events = Counter()
    for grid in grids:
        first_attempt_stages.update(grid['first_attempt_stage_counts'])
        review_events.update(grid['first_attempt_hardware_review_event_counts'])
        assert sum(grid['first_attempt_stage_counts'].values()) + grid['no_stage_startup_failures'] == 361, (
            'first-attempt stage accounting', grid['mode'], grid['profile_policy'])
    report = dict(schema=1, scope='19x19 ordered fighter-pair entry per mode; 180 stable frames; '
                  'AES and MVS platform coverage; no natural hit, result, arena-wide or ending claim',
                  status=('PASS_SCOPED_WITH_RETESTS_' if failed else 'PASS_SCOPED_') + str(len(keys)),
                  completed=len(keys), first_attempt_passed=first_passed,
                  original_startup_failures=original_failures,
                  retest_attempts=all_retests,
                  passed_retest_sessions=sum(entry['status'] == 'PASS' for entry in all_retests),
                  failed_retest_sessions=sum(entry['status'] != 'PASS' for entry in all_retests),
                  qualified=len(keys),
                  first_attempt_stage_counts=dict(sorted(first_attempt_stages.items())),
                  no_stage_startup_failures=len(original_failures),
                  first_attempt_hardware_review_event_counts=dict(sorted(review_events.items())),
                  hardware_review_interpretation='REVIEW indicators are recorded, not established physical defects; '
                  'the pairwise allowlist applies only to the exact inherited BANK_BYTE and BANK_PORT_ALIAS writes',
                  profile_counts=profile_counts, mode_counts=mode_counts,
                  game_program_sha1=normal['program_sha1'], rom_zip_sha256=normal['rom_zip_sha256'],
                  xml_sha256=normal['xml_sha256'], bios_sha256=normal['bios_sha256'],
                  mame_launcher_sha256=normal['mame_identity']['launcher_sha256'],
                  mame_inner_elf_sha256=normal['mame_identity']['inner_sha256'],
                  probe_sha256_by_grid={grid['mode']+'-'+grid['profile_policy']:grid['probe_sha256']
                                        for grid in grids},
                  inherited_hardware_issue='Two pre-fight byte writes to mirrored 0x2FFFFE '
                  'from PC 0x1C0E4 in every completed combat trace; raw hardware contract FAIL remains open',
                  physical_hardware='NOT_TESTED', grids=grids)
    output = json.dumps(report, indent=2, sort_keys=True) + '\n'
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(output, encoding='utf-8')
        print(f'PAIRWISE_AUDIT {report["status"]} {report["qualified"]}/{report["completed"]} '
              f'first_attempt={report["first_attempt_passed"]} '
              f'report={args.report}')
    else:
        print(output, end='')


if __name__ == '__main__':
    main()

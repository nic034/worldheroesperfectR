#!/usr/bin/env python3
"""Revalidate saved 19×19 Normal/Death Match pair-entry MAME evidence.

This reads the source snapshot, per-cell log and hardware trace for every
cell. It never launches MAME and never embeds ROM or image bytes in its report.
"""

import argparse
from collections import Counter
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
    assert summary['completed'] == summary['passed'] == len(rows) == 361, ('incomplete grid', mode)
    by_task = {}
    cells = []
    raw_status, stages, known_events = Counter(), Counter(), Counter()
    for row in rows:
        task = tuple(row[key] for key in ('profile', 'p1', 'p2', 'mode'))
        assert task in tasks and task not in by_task, ('unknown or duplicate cell', mode, task)
        by_task[task] = row
        case_dir = directory/saved.task_name(task)
        assert row == json.loads((case_dir/'case.json').read_text(encoding='utf-8')), (
            'summary/case mismatch', task)
        assert row['status'] == 'PASS' and not row['errors'], ('failed cell', task, row['errors'])
        log, trace = case_dir/'mame.log', case_dir/'trace.jsonl'
        assert row['log_sha256'] == sha(log) and row['trace_sha256'] == sha(trace), (
            'log or trace changed', task)
        errors, observed = saved.validate_log(task, log.read_text(encoding='utf-8', errors='replace').splitlines(),
                                              row['mame_returncode'])
        assert not errors and observed == row['observed'], ('native log disagrees', task, errors)
        hardware = validate_trace(trace, session=row['session'], case=saved.task_name(task),
                                  profile=task[0], required=BASE_COVERAGE, min_frames=180,
                                  returncode=row['mame_returncode'])
        hw_errors, known = saved.validate_hardware(hardware, observed)
        assert not hw_errors and hardware == row['hardware'] and known == row['known_hardware_violations'], (
            'hardware trace disagrees', task, hw_errors)
        counts = hardware['counts']
        assert (counts['cpu_exceptions'] == counts['resets'] ==
                counts['bank_window_mismatches'] == counts['fixed_window_mismatches'] == 0), (
            'CPU/reset/window fault', task)
        assert hardware['status'] == 'FAIL' and known == ['BANK_BYTE', 'BANK_PORT_ALIAS'], (
            'unqualified inherited hardware status', task)
        raw_status[hardware['status']] += 1
        known_events.update(hardware['event_counts'])
        stages[(task[0], observed['fight']['stage'])] += 1
        cells.append(dict(profile=task[0], p1=task[1], p2=task[2], mode=mode,
                          status='PASS', stage=observed['fight']['stage'],
                          consecutive_frames=observed['result']['consecutive'],
                          cpu_exceptions=counts['cpu_exceptions'], resets=counts['resets'],
                          bank_window_mismatches=counts['bank_window_mismatches'],
                          fixed_window_mismatches=counts['fixed_window_mismatches'],
                          hardware_contract_status=hardware['status'],
                          known_hardware_violations=known,
                          log_sha256=row['log_sha256'], trace_sha256=row['trace_sha256']))
    assert set(by_task) == set(tasks), ('missing cells', mode)
    cells.sort(key=lambda c: (c['p1'], c['p2']))
    return dict(mode=mode, profile_policy=policy, completed=361, passed=361,
                profile_counts=dict(sorted(Counter(task[0] for task in tasks).items())),
                stage_counts={str(key): value for key, value in sorted(stages.items())},
                raw_hardware_status=dict(raw_status), known_hardware_event_counts=dict(known_events),
                manifest_sha256=sha(directory/'manifest.json'),
                rom_zip_sha256=manifest['assets']['whpdm.zip'],
                xml_sha256=manifest['assets']['neogeo.xml'],
                bios_sha256={key: manifest['assets'][key] for key in ('aes.zip', 'neogeo.zip')},
                program_sha1=manifest['program_sha1'],
                mame_identity=manifest['mame_identity'],
                probe_sha256=manifest['sources'],
                local_evidence_directory=str(directory), cells=cells)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('normal_dir', type=Path)
    parser.add_argument('dm_dir', type=Path)
    parser.add_argument('--normal-inverted', type=Path)
    parser.add_argument('--dm-inverted', type=Path)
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
    report = dict(schema=1, scope='19x19 ordered fighter-pair entry per mode; 180 stable frames; '
                  'AES and MVS platform coverage; no natural hit, result, arena-wide or ending claim',
                  status='PASS_SCOPED_1444' if len(grids) == 4 else 'PASS_SCOPED_722',
                  completed=len(keys), passed=len(keys),
                  profile_counts=profile_counts, mode_counts=mode_counts,
                  game_program_sha1=normal['program_sha1'], rom_zip_sha256=normal['rom_zip_sha256'],
                  xml_sha256=normal['xml_sha256'], bios_sha256=normal['bios_sha256'],
                  mame_launcher_sha256=normal['mame_identity']['launcher_sha256'],
                  mame_inner_elf_sha256=normal['mame_identity']['inner_sha256'],
                  probe_sha256_by_grid={grid['mode']+'-'+grid['profile_policy']:grid['probe_sha256']
                                        for grid in grids},
                  inherited_hardware_issue='Two pre-fight byte writes to mirrored 0x2FFFFE '
                  'from PC 0x1C0E4 in every cell; raw hardware contract FAIL remains open',
                  physical_hardware='NOT_TESTED', grids=grids)
    output = json.dumps(report, indent=2, sort_keys=True) + '\n'
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(output, encoding='utf-8')
        print(f'PAIRWISE_AUDIT {report["status"]} {report["passed"]}/{report["completed"]} '
              f'report={args.report}')
    else:
        print(output, end='')


if __name__ == '__main__':
    main()

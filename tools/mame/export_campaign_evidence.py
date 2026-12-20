#!/usr/bin/env python3
"""Export a compact, binary-free 19×2 Normal/DM campaign evidence record."""

import argparse
import json
from pathlib import Path

import test_campaign_matrix as dm
import test_normal_campaign as normal


def load_matrix(directory, mode):
    manifest_path = directory / 'manifest.json'
    aggregate_path = directory / ('normal-campaign-results.json' if mode == 'normal'
                                  else 'campaign-results.json')
    manifest = json.loads(manifest_path.read_text())
    aggregate = json.loads(aggregate_path.read_text())
    cases = manifest['cases']
    if len(cases) != 38 or aggregate['status'] != 'PASS' or len(aggregate['runs']) != 38:
        raise ValueError(f'{mode}: incomplete or failed aggregate')
    if set(cases) != {f'{profile}-fighter-{fighter:02d}'
                      for profile in ('aes', 'mvs') for fighter in range(1, 20)}:
        raise ValueError(f'{mode}: expected exact AES/MVS × ID1–19 matrix')
    cells = []
    for name in cases:
        directory_case = directory / name
        result = json.loads((directory_case / 'case-result.json').read_text())
        log_path = directory_case / 'mame.log'
        if result['input_id'] != manifest['input_id'] or result['status'] != 'PASS' or result['reason'] != 'none':
            raise ValueError(f'{mode}: invalid case {name}')
        if result['mame_log_sha256'] != normal.sha256_file(log_path):
            raise ValueError(f'{mode}: changed log {name}')
        lines = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
        if mode == 'normal':
            checked = normal.validate_case(lines, directory_case, result['fighter'])
            if checked['status'] != 'PASS' or checked['snapshots'] != result['snapshots']:
                raise ValueError(f'{mode}: failed replay validation {name}')
            if result['rounds'] != 23 or result['results'] != 23 or result['opponents'] != 10 or result['exception_count'] != 0:
                raise ValueError(f'{mode}: wrong counters {name}')
            body = {key: result[key] for key in ('rounds', 'results', 'opponents',
                    'exception_count', 'ending_frames', 'game_over_frames', 'phases')}
            shots = {tag: meta['sha256'] for tag, meta in result['snapshots'].items()}
        else:
            checked = dm.one_result(lines, result['fighter'], 12, manifest['bank0_signature'])
            if checked['status'] != 'PASS' or checked['postfinal_route'] != result['postfinal_route']:
                raise ValueError(f'{mode}: failed replay validation {name}')
            if dm.screenshot_hashes(directory_case) != result['snapshots']:
                raise ValueError(f'{mode}: changed capture {name}')
            if result['fights'] != 12 or result['wins'] != 12 or result['exceptions'] != 0:
                raise ValueError(f'{mode}: wrong counters {name}')
            body = {key: result[key] for key in ('fights', 'wins', 'exceptions',
                    'ending_frames', 'game_over_frames', 'bank0_frame', 'postfinal_route')}
            shots = result['snapshots']
        cells.append({'profile': result['profile'], 'fighter': result['fighter'],
                      'status': result['status'], **body,
                      'log_sha256': result['mame_log_sha256'], 'png_sha256': shots})
    cells.sort(key=lambda row: (row['profile'], row['fighter']))
    return {'status': 'PASS', 'cells': cells, 'manifest_sha256': normal.sha256_file(manifest_path),
            'aggregate_sha256': normal.sha256_file(aggregate_path),
            'input_id': manifest['input_id'],
            'pins': manifest['pins'] if mode == 'normal' else
                    {'p1_sha1': manifest['p1_sha1'], 'p2_sha1': manifest['p2_sha1'],
                     'bank0_signature': manifest['bank0_signature'],
                     'fingerprints': manifest['fingerprints']}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--normal', type=Path, required=True)
    parser.add_argument('--dm', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    normal_matrix = load_matrix(args.normal, 'normal')
    dm_matrix = load_matrix(args.dm, 'dm')
    dm_zip_hashes = [value for path, value in dm_matrix['pins']['fingerprints'].items()
                     if path.endswith('/whpdm.zip')]
    if len(dm_zip_hashes) != 1 or normal_matrix['pins']['kit_zip_sha256'] != dm_zip_hashes[0]:
        raise ValueError('Normal and DM ROM ZIP pins differ')
    evidence = {'schema': 1,
                'scope': 'accelerated solo J1 selection; 19 IDs × AES/MVS × Normal/Death Match',
                'limits': ['RAM KO sentinel after 120 live frames; natural combat unqualified',
                           'PNG hashes and manually sampled frames; not every animation frame',
                           'P2-selected and two-player campaigns outside this matrix',
                           'audio captured in a separate bench'],
                'local_sources': {'normal': str(args.normal), 'dm': str(args.dm)},
                'normal': normal_matrix, 'death_match': dm_matrix}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(args.output.suffix + '.tmp')
    temporary.write_text(json.dumps(evidence, sort_keys=True, separators=(',', ':')) + '\n')
    temporary.replace(args.output)
    print(f'{args.output}: 76/76 PASS cells, log and PNG hashes verified')


if __name__ == '__main__':
    main()

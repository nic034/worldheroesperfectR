#!/usr/bin/env python3
"""Export a compact, binary-free AES solo-P2 Normal/DM ending matrix."""

import argparse
import json
from pathlib import Path
import re

import test_campaign_p2_matrix as dm
import test_normal_campaign as normal


def load_matrix(directory, mode):
    manifest_path = directory / 'manifest.json'
    aggregate_path = directory / ('normal-campaign-results.json' if mode == 'normal'
                                  else 'campaign-results.json')
    manifest = json.loads(manifest_path.read_text())
    aggregate = json.loads(aggregate_path.read_text())
    cases = manifest['cases']
    if len(cases) != 19 or aggregate['status'] != 'PASS' or len(aggregate['runs']) != 19:
        raise ValueError(f'{mode}: incomplete or failed aggregate')
    if set(cases) != {f'aes-fighter-{fighter:02d}' for fighter in range(1, 20)}:
        raise ValueError(f'{mode}: expected exact AES solo-P2 ID1–19 matrix')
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
        actor_events = [line for line in lines if 'event=ending_start ' in line]
        actor_id = ('p2=' if mode == 'normal' else 'selected_p2=') + str(result['fighter'])
        if len(actor_events) != 1 or 'actor=2 ' not in actor_events[0] or actor_id not in actor_events[0]:
            raise ValueError(f'{mode}: missing native P2 ending actor {name}')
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
            fights = [tuple(map(int, match.groups())) for line in lines
                      if (match := re.fullmatch(
                          r'WHPR_CAMPAIGN_EVENT event=fight frame=\d+ number=(\d+) '
                          r'selected_p2=(\d+) cpu_p1=(\d+) stage=[0-9a-f]{2} bank=\d+', line))]
            if (len(fights) != 12 or [row[0] for row in fights] != list(range(1, 13))
                or any(row[1] != result['fighter'] for row in fights)
                or any(not 1 <= row[2] <= 16 for row in fights[:10])
                or len({row[2] for row in fights[:10]}) != 10
                or (fights[10][2] not in {2, 6, 7, 11} if result['fighter'] == 17
                    else fights[10][2] != 17)
                or fights[11][2] != 18):
                raise ValueError(f'{mode}: wrong 12-opponent native route {name}')
            body = {key: result[key] for key in ('fights', 'wins', 'exceptions',
                    'ending_frames', 'game_over_frames', 'bank0_frame', 'postfinal_route')}
            body['opponents'] = [row[2] for row in fights]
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


def load_mvs_entry(directory, expected_side, expected_zip):
    report_path = directory / 'solo-p2-entry-results.json'
    report = json.loads(report_path.read_text())
    if report['mvs_coin_pulses'] != 1 or report['mvs_coin_side'] != expected_side or len(report['runs']) != 1:
        raise ValueError(f'MVS Coin{expected_side}: wrong input case')
    row = report['runs'][0]
    if row['profile'] != 'mvs' or row['status'] != 'OBSERVED' or report['pins']['kit_zip_sha256'] != expected_zip:
        raise ValueError(f'MVS Coin{expected_side}: wrong pin or result')
    if row['mame_log_sha256'] != normal.sha256_file(directory / 'mvs/mame.log'):
        raise ValueError(f'MVS Coin{expected_side}: changed MAME log')
    for tag in ('combat', 'final-screen'):
        key = tag.replace('-', '_') + '_png_sha256'
        path = directory / 'mvs' / (tag + '.png')
        if key in row and (not path.is_file() or row[key] != normal.sha256_file(path)):
            raise ValueError(f'MVS Coin{expected_side}: changed {tag} capture')
    if expected_side == 1:
        if row['classification'] != 'no_combat' or row['reason'] != 'frame_limit':
            raise ValueError('MVS Coin1: unexpected native entry')
    elif row['classification'] != 'other_combat' or row['players'] != 3 or not any(
        'request=03' in event and 'players=3' in event for event in row['events']
    ):
        raise ValueError('MVS Coin2: missing two-player entry evidence')
    return {'coin_side': expected_side, 'coin_pulses': 1,
            'classification': row['classification'], 'players': row['players'],
            'reason': row['reason'], 'events': row['events'],
            'mame_log_sha256': row['mame_log_sha256'],
            'report_sha256': normal.sha256_file(report_path),
            'pins': report['pins']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--normal', type=Path, required=True)
    parser.add_argument('--dm', type=Path, required=True)
    parser.add_argument('--mvs-coin1', type=Path, required=True)
    parser.add_argument('--mvs-coin2', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    normal_matrix = load_matrix(args.normal, 'normal')
    dm_matrix = load_matrix(args.dm, 'dm')
    dm_zip_hashes = [value for path, value in dm_matrix['pins']['fingerprints'].items()
                     if path.endswith('/whpdm.zip')]
    if len(dm_zip_hashes) != 1 or normal_matrix['pins']['kit_zip_sha256'] != dm_zip_hashes[0]:
        raise ValueError('Normal and DM ROM ZIP pins differ')
    mvs_entries = [load_mvs_entry(args.mvs_coin1, 1, dm_zip_hashes[0]),
                   load_mvs_entry(args.mvs_coin2, 2, dm_zip_hashes[0])]
    evidence = {'schema': 1,
                'scope': 'accelerated solo J2 selection; 19 IDs × AES × Normal/Death Match',
                'limits': ['RAM KO sentinel after 120 live frames; natural combat unqualified',
                           'PNG hashes and manually sampled frames; not every animation frame',
                           'MVS Start2 solo J2 and two-player campaigns outside this matrix',
                           'audio captured in a separate bench'],
                'local_sources': {'normal': str(args.normal), 'dm': str(args.dm),
                                  'mvs_coin1': str(args.mvs_coin1),
                                  'mvs_coin2': str(args.mvs_coin2)},
                'normal': normal_matrix, 'death_match': dm_matrix,
                'mvs_start2_single_credit_controls': mvs_entries}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(args.output.suffix + '.tmp')
    temporary.write_text(json.dumps(evidence, sort_keys=True, separators=(',', ':')) + '\n')
    temporary.replace(args.output)
    print(f'{args.output}: 38/38 PASS AES J2 cells, log and PNG hashes verified')


if __name__ == '__main__':
    main()

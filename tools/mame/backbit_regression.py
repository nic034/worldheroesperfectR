#!/usr/bin/env python3
"""Replay the original and compact WHPR carts through Death Match in MAME."""

import argparse
import csv
import json
import re
import shutil
from concurrent.futures import ThreadPoolExecutor
from itertools import zip_longest
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

from crom_deathmatch import digest, run_mame, write_csv


STAGES = range(0x15, 0x1D)
BIOS = {'aes': 'unibios40', 'neogeo': 'euro'}
CART_SIZES = {'reference': 9 << 20, 'compact': 8 << 20}
WINDOW = re.compile(r'^WINDOW_SUMMARY samples=(\d+) mismatches=(\d+) resets=(\d+)$', re.MULTILINE)
SPRITE_METRICS = ('samples', 'peak_per_line', 'frames_over_96', 'frames_with_high_tiles', 'max_tile')


def read_cart(work, label, directory):
    archive_path = directory / 'whpdm.zip'
    with ZipFile(archive_path) as archive:
        names = archive.namelist()
        if len(set(names)) != 24 or len(names) != 24:
            raise ValueError(f'{label}: expected 24 unique ROM chips')
        program = archive.read('whpr-p1.p1') + archive.read('whpr-p2.p2')
        if len(program) != CART_SIZES[label]:
            raise ValueError(f'{label}: unexpected size of P ROM')
        data = {name: digest(archive.read(name)) for name in names if name[-3:] not in ('.p1', '.p2')}
    program_path = work / f'{label}.bin'
    program_path.write_bytes(program)
    return program_path, data, digest(archive_path.read_bytes())


def replay(args, out, case, system, scenario, stage, delay, variant, rom, program):
    config = SimpleNamespace(mame=args.mame, system=system, bios=BIOS[system], bios_dir=args.bios_dir,
                             sample_every=8, select_delay=delay, timeout=args.timeout)
    for attempt in range(1, 4):
        path = out / 'runs' / case / variant
        stats = run_mame(config, path, rom, variant, case, scenario, stage, program=program)
        log = (path / 'mame.log').read_text(encoding='utf-8', errors='replace')
        if attempt == 3 or 'CROM_ERROR mode-select' not in log or '[LUA ERROR]' in log:
            break
        path.rename(path.with_name(f'{variant}-startup-{attempt}'))
    stats['attempts'] = attempt
    stats['path'] = str(path.relative_to(out))
    stats['errors'] = re.findall(r'^CROM_ERROR (.+)$', log, re.MULTILINE)
    stats['window'] = [list(map(int, row)) for row in WINDOW.findall(log)]
    stats.pop('phases', None)  # Detailed tile inventory remains alongside the captures.
    state = 'PASS' if stats['success'] else 'FAIL'
    print(f'{case} {variant} {state} (attempt {attempt})', flush=True)
    return stats


def compare_combat(left, right):
    if not left.is_file() or not right.is_file():
        return '', '', 'trace missing'
    with left.open(encoding='utf-8', newline='') as a, right.open(encoding='utf-8', newline='') as b:
        for reference, compact in zip_longest(csv.DictReader(a), csv.DictReader(b)):
            if reference is None or compact is None:
                return '', '', 'trace lengths differ'
            differences = [(field, value, compact[field]) for field, value in reference.items()
                           if field != 'frame' and value != compact[field]]
            if differences:
                fields = ', '.join(f'{field}={old}>{new}' for field, old, new in differences)
                return reference['relative'], reference['frame'], fields
    return '', '', ''


def sprite_rows(case, left, right):
    raw = []
    for path in (left, right):
        phases = {}
        if path.is_file():
            with path.open(encoding='utf-8', newline='') as stream:
                phases = {row['phase']: tuple(row[field] for field in SPRITE_METRICS)
                          for row in csv.DictReader(stream, delimiter='\t')}
        raw.append(phases)
    reference, compact = raw
    absent = ('',) * len(SPRITE_METRICS)
    return [(case, phase, *reference.get(phase, absent), *compact.get(phase, absent))
            for phase in sorted(reference.keys() | compact.keys())]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, required=True, help='Directory with the 9 MiB MAME set and XML')
    parser.add_argument('--compact', type=Path, required=True, help='Directory with the 8 MiB MAME set and XML')
    parser.add_argument('--bios-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True, help='New directory for logs and captures')
    parser.add_argument('--mame', default='mame')
    parser.add_argument('--systems', choices=tuple(BIOS), nargs='+', default=list(BIOS))
    parser.add_argument('--stages', type=lambda value: int(value, 16), choices=STAGES, nargs='+', default=list(STAGES))
    parser.add_argument('--delays', type=int, nargs='+', default=[0], help='Additional time before mode confirmation, in frames')
    parser.add_argument('--card', action='store_true', help='Add AES save, Game Over and Best Heroes for the chosen stages')
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--timeout', type=float, default=180)
    args = parser.parse_args()
    executable = shutil.which(args.mame)
    if not executable or args.jobs < 1 or any(delay < 0 for delay in args.delays):
        parser.error('MAME, at least one worker and non-negative delays are required')
    args.mame = str(Path(executable).resolve())
    args.bios_dir = args.bios_dir.resolve()
    out = args.output.resolve()
    out.mkdir(parents=True)
    sources = {label: getattr(args, label).resolve() for label in CART_SIZES}
    carts = {label: read_cart(out, label, source) for label, source in sources.items()}
    identical_chips = carts['reference'][1] == carts['compact'][1]
    if not identical_chips:
        parser.error('S, M, V and C chip bytes differ between the two carts')

    matrix = {}
    for system in args.systems:
        for stage in args.stages:
            for delay in args.delays:
                for scenario in ('arena', 'card') if system == 'aes' and args.card else ('arena',):
                    matrix[f'{system}-{scenario}-{stage:02x}-d{delay}'] = (system, scenario, stage, delay)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        tasks = [pool.submit(replay, args, out, name, *case, variant, rom, carts[variant][0])
                 for name, case in matrix.items() for variant, rom in sources.items()]
        runs = [task.result() for task in tasks]

    by_case = {(run['case'], run['variant']): run for run in runs}
    rows, combat_rows, sprites = [], [], []
    for case in matrix:
        reference, compact = by_case[case, 'reference'], by_case[case, 'compact']
        a, b = reference['frames'], compact['frames']
        left, right = out / reference['path'], out / compact['path']
        combat_rows.append((case, *compare_combat(left / 'combat.csv', right / 'combat.csv')))
        sprites.extend(sprite_rows(case, left / 'sprites.tsv', right / 'sprites.tsv'))
        for tag in sorted(a.keys() | b.keys()):
            status = 'missing' if tag not in a or tag not in b else 'same' if a[tag] == b[tag] else 'different'
            rows.append((case, tag, status, a.get(tag, ''), b.get(tag, '')))
    write_csv(out / 'captures.csv', ('case', 'capture', 'status', 'reference_sha256', 'compact_sha256'), rows)
    write_csv(out / 'combat_diffs.csv', ('case', 'relative', 'reference_frame', 'first_difference'), combat_rows)
    sprite_columns = [f'{variant}_{field}' for variant in CART_SIZES for field in SPRITE_METRICS]
    write_csv(out / 'sprite_diffs.csv', ('case', 'phase', *sprite_columns), sprites)
    summary = {'rom_sha256': {label: cart[2] for label, cart in carts.items()}, 'non_program_chips_identical': identical_chips,
               'counts': {key: sum(row[2] == key for row in rows) for key in ('same', 'different', 'missing')}, 'runs': runs}
    (out / 'results.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(f"MAME {sum(run['success'] for run in runs)}/{len(runs)}. Captures {summary['counts']}", flush=True)
    return int(any(not run['success'] for run in runs))


if __name__ == '__main__':
    raise SystemExit(main())

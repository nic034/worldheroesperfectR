#!/usr/bin/env python3
"""Reproducible ROM-free benchmark of the conservative bank interval scan.

Wall time is for the host Python process, not Neo Geo game execution.
The reference is the original full-window scan, with identical semantics.
"""
import argparse
import json
from pathlib import Path
import platform
from statistics import median
from time import perf_counter_ns

from roster_allocation_audit import common_runs, uniform_runs, intersect_runs, word_aligned

SIZE = 0x100000
BASE = 0x200000


def reference_scan(windows):
    common = uniform_runs(windows[0], BASE)
    for window in windows[1:]:
        common = intersect_runs(common, uniform_runs(window, BASE))
    return word_aligned(common)


def fixtures():
    sparse = []
    for bank in range(6):
        window = bytearray([0x11 + bank]) * SIZE
        for i in range(96):
            start = 0x800 + i * 0x2000 + (bank % 2) * 2
            window[start:start + 192] = bytes([0 if bank % 2 else 255]) * 192
            if i % 4 == 0:
                window[start + 96:start + 192] = bytes([255 if bank % 2 else 0]) * 96
        sparse.append(bytes(window))
    yield 'sparse', sparse
    yield 'dense', [bytes([v]) * (SIZE // 2) + bytes([255 - v]) * (SIZE // 2)
                    for v in (0, 255, 0, 255, 0, 255)]
    yield 'fragmented', [(bytes([v]) * 4 + b'\x11' * 60) * (SIZE // 64)
                         for v in (0, 255, 0, 255, 0, 255)]
    yield 'no_shared_padding', [b'\x11' * SIZE] + [b'\x00' * SIZE] * 5


def benchmark(repeats):
    results = []
    for name, windows in fixtures():
        expected = reference_scan(windows)
        actual = common_runs(windows, BASE)
        if actual != expected:
            raise ValueError(f'Candidate interval mismatch: {name}')
        timings = {'reference': [], 'optimized': []}
        functions = {'reference': lambda: reference_scan(windows),
                     'optimized': lambda: common_runs(windows, BASE)}
        for trial in range(repeats):
            order = ('reference', 'optimized') if trial % 2 == 0 else ('optimized', 'reference')
            for version in order:
                start = perf_counter_ns()
                result = functions[version]()
                elapsed = perf_counter_ns() - start
                if result != expected:
                    raise ValueError(f'Candidate interval mismatch in {version}: {name}')
                timings[version].append(elapsed)
        old, new = (median(timings[version]) / 1e6 for version in ('reference', 'optimized'))
        results.append({'case': name, 'candidate_intervals': len(expected),
                        'reference_median_ms': round(old, 3), 'optimized_median_ms': round(new, 3),
                        'speedup': round(old / new, 3), 'identical_intervals': True})
    return {'status': 'ROM_FREE_HOST_BENCHMARK', 'python': platform.python_version(),
            'machine': platform.machine(), 'windows_per_case': 6, 'bytes_per_window': SIZE,
            'repetitions': repeats, 'cases': results, 'game_performance_measured': False,
            'rom_written': False, 'allocation_proven': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats', type=int, default=9)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error('--repeats must be positive')
    output = json.dumps(benchmark(args.repeats), indent=2) + '\n'
    if args.report:
        with args.report.open('x') as out:
            out.write(output)
    else:
        print(output, end='')


if __name__ == '__main__':
    main()

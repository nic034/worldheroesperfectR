#!/usr/bin/env python3
"""Read-only common sprite-space survey and contract for new, authorized tiles.

Zero-filled tiles are candidates, never proof that they are unreferenced.
No commercial assets are exported, synthesized or written to ROM by this tool.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import struct
from typing import Mapping, Optional, Sequence

from neosd_c32 import BLANK_TILE, RELOCATIONS, TILE_SIZE
from verify_exports import SIZES

C32_LIMIT = 0x40000
CROM_BYTES = SIZES[-1]
# Preserve every destination of the existing C32 mapping, even its empty
# slots: a high-numbered native sprite can deliberately read a blank there.
C32_RESERVED = tuple(sorted(
    [(BLANK_TILE, BLANK_TILE + 8)] +
    [(target, target + last - first) for first, last, target in RELOCATIONS]
))
HISTORICAL_RELEASE_NEO = {
    'WHPR.neo': 'a05f1aa941e146b1c061d57e200b140a1487eb77bbaf10afb83c95389b665cbd',
    'WHPR_NeoSD_C32.neo': '1ebfeae263fc701d60d066401c08078c543e984db7952ea416069156e457d20d',
}
DEC20_RELEASE_NEO = {
    'WHPR.neo': 'de9036a08e08afab7b99675f50b4e779eb4414639a58315f0830e7d9e2832b3a',
    'WHPR_NeoSD_C32.neo': '46f9fbfbefee80ae6ca11b635b5a8a8b6d82d32d16f7f10a80f28764d260458e',
}
GEOLITH_RELEASE_NEO = {
    'WHPR.neo': 'b7e97e1ff7183747e6770a31ffb29346f76850b87c5600f825cce6451f6716c3',
    'WHPR_NeoSD_C32.neo': 'c85044f01811bc802bfb4343e487c09496764b226c0090c16a90d91cd8258b09',
}
RELEASE_NEO = {
    'WHPR.neo': '8358984488a2a5044a9dc93b3ed2a0b664d561be9f31812392395196cec5a035',
    'WHPR_NeoSD_C32.neo': '62c7d95077034d8dcd32a630d3c97bb1c2d43549f0360e6e5b5760784ce23d0b',
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def blank_runs(data: bytes):
    """Complete, tile-aligned zero runs; end exclusive, not ownership proof."""
    require(isinstance(data, bytes) and len(data) % TILE_SIZE == 0,
            'Invalid tile region')
    result = []
    for match in re.finditer(rb'\x00{128,}', data):
        first = (match.start() + TILE_SIZE - 1) // TILE_SIZE
        last = match.end() // TILE_SIZE
        if first < last:
            result.append((first, last))
    return result


def intersect(a, b):
    i = j = 0
    result = []
    while i < len(a) and j < len(b):
        x, y = a[i], b[j]
        first, last = max(x[0], y[0]), min(x[1], y[1])
        if first < last:
            result.append((first, last))
        if x[1] <= y[1]:
            i += 1
        else:
            j += 1
    return result


def subtract(runs, exclusions):
    """Remove full excluded intervals, including their zero-filled subranges."""
    result = []
    for first, last in runs:
        pos = first
        for start, end in exclusions:
            if end <= pos:
                continue
            if start >= last:
                break
            if pos < start:
                result.append((pos, start))
            pos = max(pos, end)
            if pos >= last:
                break
        if pos < last:
            result.append((pos, last))
    return result


def survey(standard: bytes, c32: bytes):
    """Survey lower C32 region; small aligned synthetic regions accepted."""
    require(isinstance(standard, bytes) and isinstance(c32, bytes)
            and len(standard) == len(c32) <= C32_LIMIT * TILE_SIZE,
            'Expected matching lower sprite regions')
    common = intersect(blank_runs(standard), blank_runs(c32))
    candidates = subtract(common, C32_RESERVED)
    return common, candidates


def read_current_region(path: Path, expected_sha256: str):
    data = path.read_bytes()
    require(len(data) == 4096 + sum(SIZES) and
            data[:4] == b'NEO\1' and struct.unpack_from('<6I', data, 4) == SIZES,
            'Unexpected compact NEO layout')
    require(sha256(data) == expected_sha256, 'Unexpected NEO SHA-256; re-audit source')
    return data[-CROM_BYTES:-CROM_BYTES + C32_LIMIT * TILE_SIZE]


def describe(ranges):
    return [{'first': hex(first), 'end_exclusive': hex(last),
             'tiles': last - first} for first, last in
            sorted(ranges, key=lambda span: (-(span[1] - span[0]), span[0]))]


def audit(directory: Path):
    standard_hash = sha256((directory / 'WHPR.neo').read_bytes())
    supported = {pair['WHPR.neo']: pair for pair in
                 (HISTORICAL_RELEASE_NEO, DEC20_RELEASE_NEO, GEOLITH_RELEASE_NEO, RELEASE_NEO)}
    require(standard_hash in supported, 'Unsupported standard NEO SHA-256')
    expected = supported[standard_hash]
    standard, c32 = (read_current_region(directory / name, digest)
                     for name, digest in expected.items())
    common, candidates = survey(standard, c32)
    return {
        'status': 'CANDIDATES_ONLY_NOT_OWNERSHIP_PROOF',
        'source_neo_sha256': expected,
        'lower_tile_region_sha256': {'standard': sha256(standard), 'c32': sha256(c32)},
        'tile_size_bytes': TILE_SIZE,
        'tile_limit_exclusive': hex(C32_LIMIT),
        'common_zero_tiles': sum(b - a for a, b in common),
        'excluded_c32_intervals': describe(C32_RESERVED),
        'candidate_zero_tiles_outside_reservations': sum(b - a for a, b in candidates),
        'candidate_ranges': describe(candidates),
        'activation_allowed': False,
        'remaining_gate': 'Prove all candidate tiles are unreferenced in standard and C32 paths; qualify actual frames and gameplay.',
    }


@dataclass(frozen=True)
class TileReservation:
    first: int
    end: int
    standard_region_sha256: str
    c32_region_sha256: str
    ownership_evidence_sha256: str

    def __post_init__(self):
        require(type(self.first) is int and type(self.end) is int and
                0 <= self.first < self.end <= C32_LIMIT,
                'Invalid lower sprite reservation')
        require(all(digest(x) for x in (self.standard_region_sha256,
                    self.c32_region_sha256, self.ownership_evidence_sha256)),
                'Missing source/ownership evidence hash')
        require(all(self.end <= start or self.first >= end
                    for start, end in C32_RESERVED), 'Reservation overlaps C32 mapping or blank tiles')


@dataclass(frozen=True)
class TilePayload:
    """Raw Neo Geo 128-byte tile provided by the resource owner."""
    index: int
    data: bytes
    sha256: str

    def __post_init__(self):
        require(type(self.index) is int and 0 <= self.index < C32_LIMIT,
                'Tile must be addressable below the NeoSD C32 limit')
        require(isinstance(self.data, bytes) and len(self.data) == TILE_SIZE,
                'A tile is exactly 128 encoded bytes')
        require(digest(self.sha256) and sha256(self.data) == self.sha256,
                'Tile payload hash mismatch')


def validate_sprite_contract(standard: bytes, c32: bytes,
                             reservations: Sequence[TileReservation],
                             payloads: Sequence[TilePayload],
                             frames: Mapping[str, Sequence[Optional[int]]]):
    """Check proposed writes and normalized frame references, without writing.

    The caller must independently verify ownership report contents and parse
    actual native animation streams. A nonempty reference list is not proof
    that all gameplay states or hardware attributes have been qualified.
    """
    _, candidates = survey(standard, c32)
    source_hashes = (sha256(standard), sha256(c32))
    reservations = tuple(reservations)
    for reservation in reservations:
        require(isinstance(reservation, TileReservation), 'Expected a tile reservation')
        require((reservation.standard_region_sha256, reservation.c32_region_sha256) ==
                source_hashes, 'Sprite source fingerprint mismatch')
        require(any(a <= reservation.first < reservation.end <= b for a, b in candidates),
                'Reservation is not a common zero range')
    intervals = sorted((r.first, r.end) for r in reservations)
    require(all(end <= start for (_, end), (start, _) in zip(intervals, intervals[1:])),
            'Overlapping sprite reservations')
    owned = set()
    for payload in payloads:
        require(isinstance(payload, TilePayload), 'Expected tile payload')
        require(payload.index not in owned, 'Duplicate tile payload')
        require(any(a <= payload.index < b for a, b in intervals),
                'Tile has no explicit reservation')
        owned.add(payload.index)
    require(isinstance(frames, Mapping) and frames, 'Missing normalized frame references')
    require(owned, 'Missing visible tile payloads')
    referenced = set()
    for name, indices in frames.items():
        require(isinstance(name, str) and name and indices, 'Invalid frame entry')
        for idx in indices:
            if idx is None:  # explicit transparent cell, no allocated tile
                continue
            require(type(idx) is int and idx in owned, 'Frame references an unowned tile')
            referenced.add(idx)
    require(owned == referenced, 'Unreferenced tile payload')
    return {'distinct_tiles': len(owned), 'frames': len(frames),
            'activation_allowed': False, 'ownership_evidence_verified': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Current Patcher OUT folder with both NEO exports')
    parser.add_argument('--report', type=Path, help='Write a new JSON report, never overwrite')
    args = parser.parse_args()
    output = json.dumps(audit(args.source), indent=2) + '\n'
    if args.report:
        with args.report.open('x', encoding='utf-8') as report:
            report.write(output)
    else:
        print(output, end='')


if __name__ == '__main__':
    main()

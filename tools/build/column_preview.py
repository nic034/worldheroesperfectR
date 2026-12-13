#!/usr/bin/env python3
"""Build the experimental SCB1 column renderer with matching floor resume maps."""

import argparse
from pathlib import Path

from dm import rsmap
from preview_rom import P1, P2, pinned_program, word_swap, write_candidate
from verify_exports import require


LOOPS = (
    (0xC406, 0xC420, '08070007', 'e31f'),  # byte mask
    (0xC42E, 0xC448, '0807000f', 'e35f'),  # word mask
    (0xC456, 0xC470, '0807001f', 'e39f'),  # long mask
)


def build(source, destination, *, neo=False):
    p1, p2 = map(word_swap, pinned_program(source))

    def replace(address, expected, updated):
        before, after = bytes.fromhex(expected), bytes.fromhex(updated)
        require(len(before) == len(after) and p1[address:address + len(before)] == before,
                f'Unexpected SCB1 instructions at {address:#x}')
        p1[address:address + len(after)] = after

    for head, tail, test, rotate in LOOPS:
        # Rotate before each row and use carry for the original mask test.
        replace(head, test + '670c', rotate + '640e4e71')
        replace(tail, rotate + '51c8ffe2', '51c8ffe44e71')

    start, end = next(region for region in rsmap.regions() if region[0] == 0xC39A)
    exits = {tail + 4 for _, tail, _, _ in LOOPS}
    for pc in exits:
        require(rsmap.kind(pc) == 5, f'Unexpected resume kind for {pc:#x}')
    before = bytes((rsmap.kind(pc) << 4) | rsmap.kind(pc + 2) for pc in range(start, end, 4))

    def resume_kind(pc):
        # At the new fall-through, DBRA has decremented D0 to -1. The
        # formula already points past the last row, with no extra +2.
        return 3 if pc in exits else rsmap.kind(pc)

    after = bytes((resume_kind(pc) << 4) | resume_kind(pc + 2) for pc in range(start, end, 4))
    for bank in range(1, 6):
        start, end = bank * 0x100000 + 0xF8800, (bank + 1) * 0x100000
        require(p2.count(before, start, end) == 1, f'Unexpected SCB1 resume map in Death Match bank {bank}')
        address = p2.index(before, start, end)
        p2[address:address + len(after)] = after

    write_candidate(source, destination, {P1: word_swap(p1), P2: word_swap(p2)},
                    neo_name='WHPR_Column_Preview.neo' if neo else None)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Patcher OUT folder')
    parser.add_argument('destination', type=Path, help='New candidate folder')
    parser.add_argument('--neo', action='store_true', help='Also export the standard NEO layout')
    args = parser.parse_args()
    build(args.source, args.destination, neo=args.neo)

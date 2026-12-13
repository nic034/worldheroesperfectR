#!/usr/bin/env python3
"""Build the Death Match intro clock visibility playtest."""

import argparse
from pathlib import Path

from preview_rom import P2, pinned_program, word_swap, write_candidate
from verify_exports import require

HELPER = 0x2FFFC0
DISPLAY = 0x2F9662
INTRO_CALL = 0x2F8EB4
INITIAL_DRAW = 0x2F93E4
TICK_DRAW = 0x2F9658

# Only draw the clock once the delayed Death Match intro has started.
# cmpi.b #$a5,$df82(a6); bne.s return; jmp DISPLAY; return: rts
DRAW_WHEN_READY = bytes.fromhex('0c2e00a5df82 6606 4ef9') + DISPLAY.to_bytes(4, 'big') + bytes.fromhex('4e75')
# Keep a separate visibility byte at $105f82, cleared on every timer init.
# Preserve the intro controller's registers and mask the floor IRQ during
# the three FIX cell writes, then tail-call the original bank-local intro.
REVEAL = bytes.fromhex('40e7 48e7fffc 007c0700 1d7c00a5df82 4eb9') + DISPLAY.to_bytes(4, 'big')
REVEAL += bytes.fromhex('4cdf3fff 46df')


def build(source, destination, *, neo=False):
    _, original = pinned_program(source)
    p2 = word_swap(original)
    for bank in range(1, 6):
        def offset(address):
            return bank * 0x100000 + address - 0x200000

        def replace(address, expected, updated):
            start = offset(address)
            require(len(expected) == len(updated) and p2[start:start + len(expected)] == expected,
                    f'Unexpected intro clock bytes in bank {bank} at {address:#x}')
            p2[start:start + len(updated)] = updated

        site = offset(INTRO_CALL)
        original_jump = bytes(p2[site:site + 6])
        require(original_jump[:2] == b'\x4e\xf9' and 0x2FD000 <= int.from_bytes(original_jump[2:], 'big') < 0x2FF000,
                f'Unexpected intro controller target in bank {bank}')
        payload = DRAW_WHEN_READY + REVEAL + original_jump
        replace(HELPER, b'\xff' * len(payload), payload)
        replace(INTRO_CALL, original_jump, b'\x4e\xf9' + (HELPER + len(DRAW_WHEN_READY)).to_bytes(4, 'big'))
        replace(INITIAL_DRAW, bytes.fromhex('6100027c'), bytes.fromhex('422edf82'))
        replace(TICK_DRAW, bytes.fromhex('61000008'), b'\x61\x00' + (HELPER - TICK_DRAW - 2).to_bytes(2, 'big'))

    write_candidate(source, destination, {P2: word_swap(p2)}, neo_name='WHPR_intro_Preview.neo' if neo else None)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Patcher OUT folder')
    parser.add_argument('destination', type=Path, help='New candidate folder')
    parser.add_argument('--neo', action='store_true', help='Also export the standard NEO layout')
    args = parser.parse_args()
    build(args.source, args.destination, neo=args.neo)

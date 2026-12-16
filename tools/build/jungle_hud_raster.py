#!/usr/bin/env python3
"""Apply the Jungle-specific HUD raster classification to the preceding P2.

The fixed P1, all other P2 banks and the original IRQ opcodes are unchanged.
The installer resides in selector 4's generated, FF-padded tail, immediately
before the existing round-clock helper. Input must be the pinned compact P2.
Source: src/asm/jungle_hud_raster.s (linked at CPU address $2FFE9C).
"""
import argparse
import hashlib
from pathlib import Path

OLD_SHA = 'fdc258299f9baf12ab12d1a001ae6692d4628e0c291a47bc0235dbc9eb8f3f29'
NEW_SHA = 'a5b7d5567ebf4dd08e32be4e9191f571ba9a08dd041c8a9dddd4edc0a2da62f4'
BANK_SIZE = 0x100000
BANK_START = 3 * BANK_SIZE  # selector 4
HOOK = 0xF8E10
CAVE = 0xFFE9C
CAVE_END = 0xFFFC0
OLD_HOOK = bytes.fromhex('4eb90002f1b4')
NEW_HOOK = bytes.fromhex('4eb9002ffe9c')
BUSY_COMPARE = 0xF9E18
OLD_COMPARE = bytes.fromhex('0c800000eac6')
PAYLOAD = bytes.fromhex(
    '4eb9002f9d660c2e00183005663840e7007c07003d7c03010532'
    '2d7c0002f1a06a8e3d7c4ef96a8c2d7c0002f1fa6b0c2d7c'
    '0002f2b06abc3d7c4ef96aba3d7ce9cc6b1c46df4ef9002fa864')


def word_swap(data):
    if len(data) % 2:
        raise ValueError('Expected even-length 68000 image')
    result = bytearray(len(data))
    result[::2], result[1::2] = data[1::2], data[::2]
    return bytes(result)


def patch_bank(bank):
    """Update an already CPU-endian selector-4 bank, checking every site."""
    if len(bank) != BANK_SIZE:
        raise ValueError('Expected one complete selector-4 bank')
    if bank[HOOK:HOOK + len(OLD_HOOK)] != OLD_HOOK:
        raise ValueError('Unexpected selector-4 install hook')
    if bank[BUSY_COMPARE:BUSY_COMPARE + len(OLD_COMPARE)] != OLD_COMPARE:
        raise ValueError('Unexpected native raster classifier')
    if bank[CAVE:CAVE_END] != b'\xff' * (CAVE_END - CAVE):
        raise ValueError('Selector-4 tail is no longer unused')
    if len(PAYLOAD) != 76 or CAVE + len(PAYLOAD) > CAVE_END:
        raise ValueError('Jungle installer exceeds the reserved tail')
    updated = bytearray(bank)
    updated[HOOK:HOOK + len(NEW_HOOK)] = NEW_HOOK
    updated[CAVE:CAVE + len(PAYLOAD)] = PAYLOAD
    return bytes(updated)


def correct(p2):
    if hashlib.sha256(p2).hexdigest() != OLD_SHA:
        raise ValueError('Expected preceding compact P2 with native raster handler')
    end = BANK_START + BANK_SIZE
    bank = word_swap(p2[BANK_START:end])
    result = p2[:BANK_START] + word_swap(patch_bank(bank)) + p2[end:]
    if hashlib.sha256(result).hexdigest() != NEW_SHA:
        raise ValueError('Jungle HUD raster output checksum mismatch')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('p2', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    corrected = correct(args.p2.read_bytes())
    with args.output.open('xb') as f:
        f.write(corrected)

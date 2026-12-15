#!/usr/bin/env python3
"""Apply Water raster correction to the preceding compact WHPR P2.

Input is the locally reconstructed Saw P2, not a stock ROM. No ROMs are
included. Each program location is verified before modifying the bank.
"""
import argparse
import hashlib
from pathlib import Path

OLD_SHA = 'd464b8eed7a71c9c4d3284bbe09331e6e18a15b62bd7caad08885aacef7ebbf2'
NEW_SHA = '62d6f021a6e943017d74f36ae51aed64aa0f54f256a5fb75d3458544fb226d5d'


def correct(p2):
    if hashlib.sha256(p2).hexdigest() != OLD_SHA:
        raise ValueError('Expected the preceding Saw compact P2')
    # Translate the 68000 byte order into the cartridge word-swapped format.
    a = bytearray(p2)
    a[::2], a[1::2] = p2[1::2], p2[::2]

    def replace(address, old, new):
        index = 0x100000 + address - 0x200000  # selector 2
        if len(old) != len(new) or a[index:index+len(old)] != old:
            raise ValueError(f'Unexpected code at {address:06X}')
        a[index:index+len(old)] = new

    def patch(address, old, new):
        replace(address, bytes.fromhex(old), bytes.fromhex(new))

    # Run foreground copy before B2_POS on Water and Cage.
    patch(0x2f92cc, '4ebaf8de4eb9002f8302', '6100f0344eb9002f8bac')
    patch(0x2f930c, '4ebaf89e4eb9002f8302', '6100eff44eb9002f8bac')
    # water_raster.s: stage-gated install and fallback.
    replace(0x2f85d6, bytes(26), bytes.fromhex(
        '4eb9002f9d660c2e0015300566064ef90002f1c24ef9002fa864'))
    replace(0x2f877e, bytes(20), bytes.fromhex(
        '0c2e0015300566064ef90002ced04ef90010eaf0'))
    # Same native resume handler as the previous Saw implementation.
    native = bytes(a[0x2f86e0:0x2f877e])
    replace(0x2f86e0, bytes(0x9e), native)
    patch(0x2f8e10, '61000f544eb9002fa864', '4eb9002f85d64e714e71')
    patch(0x2f9fe6, '4ef90010eaf0', '4ef9002f877e')
    result = bytearray(len(a))
    result[::2], result[1::2] = a[1::2], a[::2]
    if hashlib.sha256(result).hexdigest() != NEW_SHA:
        raise ValueError('Water update output checksum mismatch')
    return bytes(result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('p2', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    with args.output.open('xb') as f:
        f.write(correct(args.p2.read_bytes()))

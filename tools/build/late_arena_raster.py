#!/usr/bin/env python3
"""Update selectors 5 and 6 of the preceding Water compact P2.

Only a locally reconstructed, hash-verified input is accepted. No ROM
is distributed here. The installer and native resume are the same
paired floor implementation already used in Water and Saw.
"""
import argparse
import hashlib
from pathlib import Path

OLD_SHA = '62d6f021a6e943017d74f36ae51aed64aa0f54f256a5fb75d3458544fb226d5d'
NEW_SHA = 'fdc258299f9baf12ab12d1a001ae6692d4628e0c291a47bc0235dbc9eb8f3f29'


def correct(p2):
    if hashlib.sha256(p2).hexdigest() != OLD_SHA:
        raise ValueError('Expected the preceding Water compact P2')
    a = bytearray(len(p2))
    a[::2], a[1::2] = p2[1::2], p2[::2]

    def replace(selector, address, old, new):
        index = (selector - 1) * 0x100000 + address - 0x200000
        if len(old) != len(new) or a[index:index+len(old)] != old:
            raise ValueError(f'Unexpected code in bank {selector} at {address:06X}')
        a[index:index+len(old)] = new

    native = bytes(a[0x2f86e0:0x2f877e])
    for bank in (5, 6):
        replace(bank, 0x2f85d6, bytes(12), bytes.fromhex('4eb9002f9d664ef90002f1c2'))
        replace(bank, 0x2f86e0, bytes(158), native)
        replace(bank, 0x2f8e10, bytes.fromhex('61000f544eb9002fa864'),
                bytes.fromhex('4eb9002f85d64e714e71'))
        replace(bank, 0x2f9fe6, bytes.fromhex('4ef90010eaf0'), bytes.fromhex('4ef90002ced0'))
    result = bytearray(len(a))
    result[::2], result[1::2] = a[1::2], a[::2]
    if hashlib.sha256(result).hexdigest() != NEW_SHA:
        raise ValueError('Late arena output checksum mismatch')
    return bytes(result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('p2', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    with args.output.open('xb') as f:
        f.write(correct(args.p2.read_bytes()))

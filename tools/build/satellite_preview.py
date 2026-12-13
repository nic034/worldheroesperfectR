#!/usr/bin/env python3
"""Build the experimental Satellite Beam voice-routing patch."""

import argparse
import hashlib
from pathlib import Path
from zipfile import ZipFile

from preview_rom import M1, pinned_program, write_candidate
from verify_exports import require

M1_SHA1 = 'aa31aa5059d0a9f83ab8b98a6360430f9dea0bcd'
DISPATCH = 0x2007F
VOICE_ROUTINE = 0x20140  # Bank 8, Z80 address $8140.

# Called while M1 bank 8 is still mapped. Do the displaced LDIR first.
# FB11 and FB51 are the driver flags for voices 5 and 6. The driver retains
# control of priorities when both voices are busy. FD58 records the previous
# A3 voice so a burst can reuse voice 5 after its first key-on.
ROUTING = bytes.fromhex('''
    edb0 3a4bfd fea3 2021
    3a51fb fe08 2012
    3a11fb fe08 2007
    3a58fd fe10 2004
    3e10 1802 3e20
    3258fd 32f2fd
    3e02 c9
''')


def build(source, destination, *, neo=False):
    pinned_program(source)
    with ZipFile(source / 'whpdm.zip') as archive:
        sound = bytearray(archive.read(M1))
    require(hashlib.sha1(sound).hexdigest() == M1_SHA1, 'Preview requires the pinned M1')
    require(sound[DISPATCH:DISPATCH + 7] == bytes.fromhex('edb03e02db0bfb'), 'Unexpected audio dispatch')
    require(sound[VOICE_ROUTINE:VOICE_ROUTINE + len(ROUTING)] == bytes(len(ROUTING)),
            'Audio routine reservation is already occupied')
    sound[DISPATCH:DISPATCH + 4] = bytes.fromhex('cd408100')
    sound[VOICE_ROUTINE:VOICE_ROUTINE + len(ROUTING)] = ROUTING
    write_candidate(source, destination, {M1: sound}, neo_name='WHPR_satellite_Preview.neo' if neo else None)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Patcher OUT folder')
    parser.add_argument('destination', type=Path, help='New candidate folder')
    parser.add_argument('--neo', action='store_true', help='Also export the standard NEO layout')
    args = parser.parse_args()
    build(args.source, args.destination, neo=args.neo)

#!/usr/bin/env python3
"""Decode the three flash-cartridge exports and compare them to the MAME set."""

import argparse
import hashlib
import struct
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from prepare_inputs import WH2, games

MIB = 1 << 20
SIZES = (8 * MIB, 128 << 10, 256 << 10, 8 * MIB, 0, 64 * MIB)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def archives(directory):
    xml = ET.parse(directory / 'neogeo.xml')
    types = ['maincpu', 'fixed', 'audiocpu', 'ymsnd:adpcma', 'sprites']
    with ZipFile(directory / 'whpdm.zip') as archive:
        require(len(archive.namelist()) == len(set(archive.namelist())) == 24, 'Expected 24 unique MAME chips')
        groups = []
        for region in types:
            records = xml.findall(f".//dataarea[@name='{region}']/rom")
            pieces = []
            for record in sorted(records, key=lambda rom: int(rom.get('offset'), 0)):
                name = record.get('name')
                data = archive.read(name)
                require(len(data) == int(record.get('size'), 0), f'Wrong MAME size: {name}')
                require(f'{zlib.crc32(data):08x}' == record.get('crc'), f'Wrong MAME CRC: {name}')
                require(hashlib.sha1(data).hexdigest() == record.get('sha1'), f'Wrong MAME SHA-1: {name}')
                pieces.append(data)
            groups.append(pieces)
    p, s, m, v, c = groups
    require(len(p) == 2 and len(s) == len(m) == 1 and len(v) == 4 and len(c) == 16, 'Wrong chip layout')
    return b''.join(p), s[0], m[0], b''.join(v), c


def verify_neo(path, p, s, m, v, chips):
    with path.open('rb') as file:
        head = file.read(4096)
        require(len(head) == 4096 and head[:4] == b'NEO\1' and struct.unpack_from('<6I', head, 4) == SIZES,
                'Invalid compact NEO header')
        for label, data in zip(('P', 'S', 'M', 'V'), (p, s, m, v)):
            require(file.read(len(data)) == data, f'NEO {label} differs from MAME')
        for index in range(0, len(chips), 2):
            left, right = chips[index:index + 2]
            pair = file.read(len(left) + len(right))
            require(pair[::2] == left and pair[1::2] == right, f'NEO sprite pair {index // 2 + 1} differs from MAME')
        require(not file.read(1), 'Extra bytes after NEO sprites')


def verify_satellite_samples(stock_zip, m, v):
    stock = games(stock_zip, 'wh2', WH2)
    original_program = stock['057-m1.m1']
    original_audio = stock['057-v1.v1'] + stock['057-v2.v2']
    for command in (0xAA, 0xA3):
        source = 0x644A + command * 4
        destination = 0x20200 + command * 4
        entry = original_program[source:source + 4]
        require(entry == m[destination:destination + 4], f'Satellite command {command:02X} changed')
        index = entry[2]
        before = struct.unpack_from('<HH', original_program, 0x4C4E + index * 6)
        after = struct.unpack_from('<HH', m, 0x20600 + index * 6)
        old_start, old_end = before[0] << 8, (before[1] + 1) << 8
        new_start, new_end = after[0] << 8, (after[1] + 1) << 8
        require(0 <= old_start < old_end <= len(original_audio) and 0 <= new_start < new_end <= len(v),
                f'Satellite command {command:02X} has an invalid ADPCM range')
        require(original_audio[old_start:old_end] == v[new_start:new_end],
                f'Satellite command {command:02X} sample differs from WH2')


def check_backbit(path, p, s, m, v, chips):
    entries = {'pd': p, 'sd': s, 'md': m, 'va': v, 'cl': b''.join(chips[::2]), 'ch': b''.join(chips[1::2])}
    with ZipFile(path) as archive:
        require(sorted(archive.namelist()) == sorted(f'whpr.{ext}' for ext in entries), 'Unexpected BackBit files')
        for ext, data in entries.items():
            require(archive.read(f'whpr.{ext}') == data, f'BackBit {ext} differs from MAME')


def check_darksoft(path, p, s, m, v, chips):
    entries = {'prom': p, 'srom': s, 'm1rom': m, 'vroma0': v, 'fpga': b'10'}
    with ZipFile(path) as archive:
        require(sorted(archive.namelist()) == sorted(f'whpr/{name}' for name in (*entries, 'crom0')),
                'Unexpected Darksoft files')
        for name, data in entries.items():
            require(archive.read(f'whpr/{name}') == data, f'Darksoft {name} differs from the expected bytes')
        with archive.open('whpr/crom0') as file:
            for index in range(0, len(chips), 2):
                left, right = chips[index:index + 2]
                pair = file.read(len(left) + len(right))
                require(pair[::4] == left[::2] and pair[1::4] == left[1::2] and
                        pair[2::4] == right[::2] and pair[3::4] == right[1::2],
                        f'Darksoft sprite pair {index // 2 + 1} differs from MAME')
            require(not file.read(1), 'Extra bytes after Darksoft sprites')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='Patcher OUT folder built with --backbit --darksoft')
    parser.add_argument('--satellite-reference', type=Path, metavar='WH2_ZIP',
                        help='Check the standard NEO and compare the two laser samples to stock WH2')
    args = parser.parse_args()
    directory = args.output
    try:
        parts = archives(directory)
        if args.satellite_reference:
            verify_neo(directory / 'WHPR.neo', *parts)
            verify_satellite_samples(args.satellite_reference, parts[2], parts[3])
            print('PASS WHPR.neo: Satellite Beam command entries and samples match WH2')
            return
        for checker, name in ((verify_neo, 'WHPR.neo'), (check_backbit, 'WHPR_BackBit.zip'),
                              (check_darksoft, 'WHPR_Darksoft.zip')):
            checker(directory / name, *parts)
            print(f'PASS {name}: program, sound and all 16 sprite chips match MAME')
    except (OSError, ValueError, KeyError, BadZipFile, ET.ParseError) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    main()

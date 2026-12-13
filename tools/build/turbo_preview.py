#!/usr/bin/env python3
"""Build a disposable native Turbo MAME candidate from the pinned compact kit."""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from verify_exports import archives, require, verify_neo

P1 = 'whpr-p1.p1'
P1_SHA1 = 'e5ca1803c8ec49b329589f499e929633facdf92c'
P2_SHA1 = '8678b9f357429a8af9a3d04955d2204e6efd4808'
ORIGIN = 0x2CD2C
LIMIT = 0x2CF38
ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'src/asm/turbo_preview.s'


def word_swap(data):
    swapped = bytearray(len(data))
    swapped[0::2], swapped[1::2] = data[1::2], data[0::2]
    return swapped


def assemble():
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        obj, elf, payload = (work / name for name in ('turbo.o', 'turbo.elf', 'turbo.bin'))
        subprocess.run(['m68k-linux-gnu-as', '-m68000', '--defsym', 'MS_RUN=0x239e1e',
                        '-o', obj, SOURCE], check=True)
        subprocess.run(['m68k-linux-gnu-ld', '-e', 'turbo_select', '-Ttext', hex(ORIGIN),
                        '-o', elf, obj], check=True)
        subprocess.run(['m68k-linux-gnu-objcopy', '-j', '.text', '-O', 'binary', elf, payload], check=True)
        symbols = {}
        for line in subprocess.check_output(['m68k-linux-gnu-nm', elf], text=True).splitlines():
            fields = line.split()
            if len(fields) == 3 and fields[2].startswith('turbo_'):
                symbols[fields[2]] = int(fields[0], 16)
        return payload.read_bytes(), symbols


def build(source, destination, *, neo=False):
    program, *_ = archives(source)
    original = program[:0x200000]
    require(hashlib.sha1(original).hexdigest() == P1_SHA1, 'Turbo preview requires the pinned compact P1')
    require(hashlib.sha1(program[0x200000:]).hexdigest() == P2_SHA1, 'Turbo preview requires the pinned compact P2')
    payload, symbols = assemble()
    require(ORIGIN + len(payload) <= LIMIT, 'Turbo preview exceeds its candidate reservation')
    rom = word_swap(original)

    def replace(address, expected, updated):
        require(len(expected) == len(updated) and rom[address:address + len(expected)] == expected,
                f'Unexpected P1 bytes at {address:#x}')
        rom[address:address + len(updated)] = updated

    replace(ORIGIN, bytes(len(payload)), payload)
    replace(0x4D78C, bytes.fromhex('4eb900239e1e'), b'\x4e\xb9' + symbols['turbo_select'].to_bytes(4, 'big'))
    replace(0x9C58, bytes.fromhex('d16d0002d06d0012'),
            b'\x4e\xf9' + symbols['turbo_move'].to_bytes(4, 'big') + b'\x4e\x71')
    replace(0xD8DE, bytes.fromhex('4eb9000091e0'), b'\x4e\xb9' + symbols['turbo_reset'].to_bytes(4, 'big'))
    updated = word_swap(rom)
    xml = ET.parse(source / 'neogeo.xml')
    entry = xml.find(f".//rom[@name='{P1}']")
    entry.set('crc', f'{zlib.crc32(updated):08x}')
    entry.set('sha1', hashlib.sha1(updated).hexdigest())
    destination.mkdir(parents=True, exist_ok=False)
    with ZipFile(source / 'whpdm.zip') as inp, ZipFile(destination / 'whpdm.zip', 'x', ZIP_DEFLATED) as out:
        for name in inp.namelist():
            out.writestr(name, updated if name == P1 else inp.read(name))
    xml.write(destination / 'neogeo.xml', encoding='utf-8', xml_declaration=True)
    (destination / 'turbo-symbols.json').write_text(json.dumps(symbols, indent=2) + '\n')
    parts = archives(destination)
    if neo:
        sys.path.insert(0, str(ROOT / 'patches'))
        from WHPR_Patcher import layout, make_neo

        with ZipFile(destination / 'whpdm.zip') as archive:
            chips = {name: archive.read(name) for name in archive.namelist()}
        _, ordered = layout((destination / 'neogeo.xml').read_bytes())
        path = destination / 'WHPR_Turbo_Preview.neo'
        digest = make_neo(path, chips, ordered, None)
        verify_neo(path, *parts)
        print(f'{path.name} SHA-256 {digest}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Patcher OUT folder')
    parser.add_argument('destination', type=Path, help='New candidate folder')
    parser.add_argument('--neo', action='store_true', help='Also build the standard MiSTer-compatible NEO layout')
    options = parser.parse_args()
    build(options.source, options.destination, neo=options.neo)

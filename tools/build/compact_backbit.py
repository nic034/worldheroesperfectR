#!/usr/bin/env python3
"""Build the 8 MiB compact PROM from the verified Zeus Saturn release."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[2]
ASSEMBLY = ROOT / 'src/asm'
sys.path.insert(0, str(ROOT / 'patches'))
sys.path.insert(0, str(ROOT / 'tools/analyse'))

import WHPR_Patcher as patcher
from rd import word_swap

M = patcher.M


def prepare_program(work, path, chip, tag):
    with ZipFile(path) as archive:
        names = {name.lower(): name for name in archive.namelist()}
        member, = [names[chip + suffix] for suffix in ('.p1', '.rom') if chip + suffix in names]
        program = word_swap(archive.read(member))
    patcher.require(len(program) == 2 * M, f'{path}: wrong program ROM size')
    (work / f'{tag}_lo.bin').write_bytes(program[M:])
    (work / f'{tag}_hi.bin').write_bytes(program[:M])


def build_dm(work, compact):
    env = dict(os.environ, WHPR_BUILD_DIR=str(work), WHPR_COMPACT_BANKS=str(int(compact)),
               WHPR_RASTER_SAFE_RETURNS='0')
    env['PYTHONPATH'] = os.pathsep.join((str(ROOT / 'tools/analyse'), env.get('PYTHONPATH', '')))
    subprocess.run([sys.executable, str(ROOT / 'tools/build/dm/build_dm.py')],
                   cwd=work, env=env, check=True)
    metadata = json.loads((work / 'dm_patches.json').read_text())
    patches = {address: bytes.fromhex(value) for address, value, _ in metadata['patches']}
    banks = [word_swap((work / f'bank{bank}.bin').read_bytes()) for bank in
             sorted({entry['bank'] for entry in metadata['info']})]
    patcher.require(all(len(bank) == M for bank in banks), 'Invalid DM bank size')
    return patches, banks


def build(stock, wh2, reference, output):
    xml = (reference / 'neogeo.xml').read_bytes()
    with ZipFile(reference / 'whpdm.zip') as archive:
        patcher.require(len(patcher.unique(archive)) == 24, 'Expected 24 reference ROMs')
        result = {name: archive.read(name) for name in archive.namelist()}
    patcher.require(patcher.identity(result['whpr-p2.p2']) == patcher.ZEUS_SATURN_P2,
                    'Expected the original Zeus Saturn P2')
    patcher.enforce_release(reference / 'whpdm.zip', result, xml,
                            {'neo_sha256': patcher.ZEUS_SATURN_NEO_SHA256}, print)
    with tempfile.TemporaryDirectory(prefix='whpr-dm-') as scratch:
        work = Path(scratch)
        (work / 'dm').mkdir()
        prepare_program(work, stock, '090-p1', 'whp')
        prepare_program(work, wh2, '057-p1', 'wh2')
        for name, defs in (('dmsw', []), ('palhelp', ['--defsym', 'DMPAL=0x2f7800'])):
            subprocess.run(['m68k-linux-gnu-as', '-m68000', *defs, '-o', f'{name}.o',
                            str(ASSEMBLY / f'{name}.s')], cwd=work, check=True)
            subprocess.run(['m68k-linux-gnu-ld', '-T', str(ASSEMBLY / f'{name}.ld'),
                            '-o', f'{name}.elf', f'{name}.o'], cwd=work, check=True)
            with (work / f'{name}.sym').open('wb') as symbols:
                subprocess.run(['m68k-linux-gnu-nm', f'{name}.elf'], cwd=work,
                               stdout=symbols, check=True)

        old_patches, old_banks = build_dm(work, compact=False)
        new_patches, new_banks = build_dm(work, compact=True)
        raster_symbols = dict(token.split('=', 1) for token in
                              (work / 'dm/b2syms.txt').read_text().split() if '=' in token)

    original_p2 = result['whpr-p2.p2']
    patcher.require(original_p2[M:] == b''.join(old_banks), 'Reference DM banks differ from source build')
    patcher.require(old_patches.keys() == new_patches.keys(), 'Unexpected change to the fixed P1 patch map')
    fixed_p1 = bytearray(word_swap(result['whpr-p1.p1']))
    for address, old_bytes in old_patches.items():
        new_bytes = new_patches[address]
        limit = address + len(old_bytes)
        patcher.require(fixed_p1[address:limit] == old_bytes and len(new_bytes) == len(old_bytes),
                        f'Fixed P1 patch mismatch at {address:#x}')
        fixed_p1[address:limit] = new_bytes
    result['whpr-p1.p1'] = word_swap(fixed_p1)
    result['whpr-p2.p2'] = original_p2[:M] + b''.join(new_banks)
    patcher.require(len(result['whpr-p2.p2']) == 6*M, 'Compact P2 must contain exactly six banks')

    softlist = ET.fromstring(xml)
    main = softlist.find(".//dataarea[@name='maincpu']")
    main.set('size', '0x800000')
    for member in main:
        size, crc, sha = patcher.identity(result[member.get('name')])
        member.attrib.update(size=hex(size), crc=crc, sha1=sha)
    xml = (b'<?xml version="1.0"?>\n<!DOCTYPE softwarelist SYSTEM "softwarelist.dtd">\n'
           + ET.tostring(softlist, encoding='utf-8') + b'\n')
    patcher.layout(xml)
    output.mkdir()
    with ZipFile(output / 'whpdm.zip', 'x', ZIP_DEFLATED) as archive:
        for name, data in result.items():
            archive.writestr(name, data)
    (output / 'neogeo.xml').write_bytes(xml)
    (output / 'whpdm-raster.json').write_text(json.dumps({
        'sha256': hashlib.sha256((output / 'whpdm.zip').read_bytes()).hexdigest(),
        'B2_RSLOW_WRITE': int(raster_symbols['B2_RSLOW_WRITE'], 0),
    }, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stock', type=Path, help='Original WHP ZIP')
    parser.add_argument('wh2', type=Path, help='Original WH2 ZIP')
    parser.add_argument('reference', type=Path, help='Directory with the verified 9 MiB WHPR ZIP and XML')
    parser.add_argument('output', type=Path, help='New directory for the compact MAME build')
    args = parser.parse_args()
    build(args.stock, args.wh2, args.reference, args.output)

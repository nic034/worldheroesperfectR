"""Read and package local program-ROM previews against the pinned compact kit."""

import hashlib
import sys
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from verify_exports import archives, require, verify_neo

P1 = 'whpr-p1.p1'
P2 = 'whpr-p2.p2'
M1 = 'whpr-m1.m1'
P1_SIZE = 0x200000
P1_SHA1 = 'e5ca1803c8ec49b329589f499e929633facdf92c'
P2_SHA1 = '8678b9f357429a8af9a3d04955d2204e6efd4808'
HISTORICAL_PROGRAM = (P1_SHA1, P2_SHA1)


def pinned_program(source, *, accepted=(HISTORICAL_PROGRAM,)):
    program, *_ = archives(source)
    p1, p2 = program[:P1_SIZE], program[P1_SIZE:]
    fingerprints = (hashlib.sha1(p1).hexdigest(), hashlib.sha1(p2).hexdigest())
    require(fingerprints in accepted, 'Expected a supported compact P1/P2 pair')
    return p1, p2


def word_swap(data):
    swapped = bytearray(len(data))
    swapped[0::2], swapped[1::2] = data[1::2], data[0::2]
    return swapped


def write_candidate(source, destination, replacements, *, neo_name=None):
    xml = ET.parse(source / 'neogeo.xml')
    for name, program in replacements.items():
        require(name in (P1, P2, M1), f'Unexpected program ROM: {name}')
        entry = xml.find(f".//rom[@name='{name}']")
        entry.set('crc', f'{zlib.crc32(program):08x}')
        entry.set('sha1', hashlib.sha1(program).hexdigest())
    destination.mkdir(parents=True, exist_ok=False)
    with ZipFile(source / 'whpdm.zip') as inp, ZipFile(destination / 'whpdm.zip', 'x', ZIP_DEFLATED) as out:
        for name in inp.namelist():
            out.writestr(name, replacements[name] if name in replacements else inp.read(name))
    xml.write(destination / 'neogeo.xml', encoding='utf-8', xml_declaration=True)

    parts = archives(destination)
    if neo_name:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'patches'))
        from WHPR_Patcher import layout, make_neo

        with ZipFile(destination / 'whpdm.zip') as archive:
            chips = {name: archive.read(name) for name in archive.namelist()}
        _, ordered = layout((destination / 'neogeo.xml').read_bytes())
        path = destination / neo_name
        digest = make_neo(path, chips, ordered, None)
        verify_neo(path, *parts)
        print(f'{path.name} SHA-256 {digest}')

#!/usr/bin/env python3
"""Apply a local WHPR playtest overlay to an OUT folder from the IPS kit."""

import argparse
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from WHPR_Patcher import (MAME_XML_HEADER, apply_ips, identity, layout, make_neo,
                          require, standard_mame_xml, unique, write_verified_zip)

PACK = Path(__file__).with_name('WHPR_Previews.json')


def manifest_digest(identities):
    return hashlib.sha256(json.dumps(identities, sort_keys=True).encode('ascii')).hexdigest()


def build(source, destination, name):
    require(not destination.exists() and not destination.is_symlink(), 'Choose a new preview folder')
    pack = json.loads(PACK.read_text(encoding='ascii'))
    require(pack['version'] == 1, 'Unknown preview pack version')
    entry = pack['previews'][name]
    xml = (source / 'neogeo.xml').read_bytes()
    expected, ordered = layout(xml)
    require(manifest_digest(expected) == pack['base_manifest_sha256'],
            'This preview requires a fresh OUT from the supported WHPR_IPS.zip')
    with ZipFile(source / 'whpdm.zip') as archive:
        require(unique(archive) == set(expected), 'MAME archive does not match the software list')
        chips = {chip: archive.read(chip) for chip in expected}
    require(all(identity(data) == expected[chip] for chip, data in chips.items()),
            'MAME archive contains a ROM with an unexpected fingerprint')

    tree = ET.fromstring(xml)
    for chip, patch in entry['chips'].items():
        data = apply_ips(chips[chip], bytes.fromhex(patch['ips']))
        target = tuple(patch['identity'])
        require(identity(data) == target, f'Preview fingerprint mismatch for {chip}')
        chips[chip] = data
        node = tree.find(f".//rom[@name='{chip}']")
        node.set('crc', target[1])
        node.set('sha1', target[2])
    updated = standard_mame_xml(MAME_XML_HEADER + ET.tostring(tree, encoding='utf-8') + b'\n')
    target, target_order = layout(updated)
    require(target_order == ordered and all(identity(data) == target[chip] for chip, data in chips.items()),
            'Preview output does not match the software list')

    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.whpr-preview-', dir=destination.parent) as temp:
        staged = Path(temp)
        write_verified_zip(staged / 'whpdm.zip', chips, 'Playtest')
        (staged / 'neogeo.xml').write_bytes(updated)
        if 'symbols' in entry:
            (staged / 'turbo-symbols.json').write_text(json.dumps(entry['symbols'], indent=2) + '\n', encoding='ascii')
        neo = f'WHPR_{name}_Preview.neo'
        digest = make_neo(staged / neo, chips, ordered, entry['neo_sha256'])
        destination.mkdir(exist_ok=False)
        for file in staged.iterdir():
            file.rename(destination / file.name)
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Patcher OUT folder')
    parser.add_argument('destination', type=Path, help='New folder for playtest files')
    parser.add_argument('preview', choices=('turbo', 'jungle', 'satellite', 'intro', 'mister'))
    args = parser.parse_args()
    try:
        digest = build(args.source, args.destination, args.preview)
    except (OSError, ValueError, BadZipFile, KeyError, ET.ParseError) as error:
        parser.exit(1, f'{error}\n')
    print(f'PASS {args.preview}: NEO SHA-256 {digest}')


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Generate the tiny IPS manifest from the checked local preview builds."""

import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from mkips import ips_create
from verify_exports import archives, require

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'patches'))
from WHPR_Patcher import identity, layout, make_neo
from WHPR_Preview import manifest_digest


def manifest(base, previews):
    archives(base)
    expected, ordered = layout((base / 'neogeo.xml').read_bytes())
    document = {'version': 1, 'base_manifest_sha256': manifest_digest(expected), 'previews': {}}
    with ZipFile(base / 'whpdm.zip') as archive:
        original = {name: archive.read(name) for name in expected}
    for label, path in previews.items():
        archives(path)
        target, order = layout((path / 'neogeo.xml').read_bytes())
        require(order == ordered, f'{label} changed the cartridge layout')
        with ZipFile(path / 'whpdm.zip') as archive:
            chips = {name: archive.read(name) for name in target}
        changes = {}
        for name, new in chips.items():
            if new != original[name]:
                require(name in ordered[0] + ordered[2], f'{label} changed a chip outside program/sound code')
                changes[name] = {'identity': identity(new), 'ips': ips_create(original[name], new).hex()}
        require(changes, f'{label} contains no changes')
        with TemporaryDirectory() as work:
            digest = make_neo(Path(work) / 'preview.neo', chips, ordered, None)
        entry = {'neo_sha256': digest, 'chips': changes}
        if label == 'turbo':
            entry['symbols'] = json.loads((path / 'turbo-symbols.json').read_text(encoding='ascii'))
        document['previews'][label] = entry
    return document


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('base', 'turbo', 'jungle', 'satellite', 'manifest'):
        parser.add_argument(option, type=Path)
    parser.add_argument('--intro', type=Path, help='Also include the intro clock visibility playtest')
    parser.add_argument('--mister', type=Path, help='Also include the combined intro and Satellite Beam playtest')
    args = parser.parse_args()
    previews = {'turbo': args.turbo, 'jungle': args.jungle, 'satellite': args.satellite}
    if args.intro is not None:
        previews['intro'] = args.intro
    if args.mister is not None:
        previews['mister'] = args.mister
    data = manifest(args.base, previews)
    with args.manifest.open('x', encoding='ascii', newline='\n') as output:
        json.dump(data, output, indent=2)
        output.write('\n')

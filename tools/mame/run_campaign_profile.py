#!/usr/bin/env python3
"""Launch an ending grid with explicit, immutable WHPR kit pins.

This separate entry point preserves the byte-pinned manifests of earlier
campaign runs; changing the underlying runners' defaults would invalidate
their `--resume` provenance.
"""

import argparse
import hashlib
import os
from pathlib import Path
import sys
from zipfile import ZipFile

import test_normal_campaign as normal


P1 = 'c883ff8a8e0a0e1b09b658ebcc1339e668376731'
P2 = 'd242ef038acb29d8e8612ccccdeb686529bf95e2'
KITS = {
    'final-qa-a': '04d79d8b7dd855c65f28077667f33ebc592f1f8d0f572c06701d7ac87b5002dd',
    'final-qa-b': '3eca8758aea1c8a20974efb102aecc16ffcc683a45b2d0294d0cf65e0387a9b4',
    'final-ending-evidence': 'db163b2120a96a933d89f435c3906e295c102e2a592f324a0058c2de83743ee5',
}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('mode', choices=('normal', 'dm'))
    parser.add_argument('--kit-profile', choices=KITS, required=True)
    parser.add_argument('--kit-dir', type=Path, required=True)
    args, forwarded = parser.parse_known_args()
    if any(arg.startswith(('--expected-', '--kit-dir', '--hashpath')) for arg in forwarded):
        parser.error('ROM source and expected hashes must come from this profile')
    kit = args.kit_dir.resolve()
    path = kit / 'whpdm.zip'
    if not path.is_file() or normal.sha256_file(path) != KITS[args.kit_profile]:
        parser.error('WHPR kit ZIP does not match the selected profile')
    with ZipFile(path) as archive:
        p1 = hashlib.sha1(archive.read('whpr-p1.p1')).hexdigest()
        p2 = hashlib.sha1(archive.read('whpr-p2.p2')).hexdigest()
    if (p1, p2) != (P1, P2):
        parser.error('WHPR program ROM hashes do not match the final campaign profile')
    script = Path(__file__).with_name('test_normal_campaign.py' if args.mode == 'normal'
                                      else 'test_campaign_matrix.py')
    if args.mode == 'normal':
        pins = ['--kit-dir', str(kit), '--expected-kit-sha256', KITS[args.kit_profile]]
    else:
        pins = ['--hashpath', str(kit), '--expected-p1-sha1', P1,
                '--expected-p2-sha1', P2]
    os.execv(sys.executable, [sys.executable, str(script), *pins, *forwarded])


if __name__ == '__main__':
    main()

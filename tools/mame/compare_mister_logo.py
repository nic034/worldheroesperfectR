#!/usr/bin/env python3
"""Compare matched native MiSTer title captures with the qualified MAME frames."""
import argparse
import hashlib
import json
import math
from pathlib import Path

from test_release_logo import NEO_HASH


def crop(value):
    numbers = tuple(map(int, value.split(',')))
    if len(numbers) != 4 or numbers[2] <= numbers[0] or numbers[3] <= numbers[1]:
        raise argparse.ArgumentTypeError('Expected left,top,right,bottom')
    return numbers


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--neo', required=True, type=Path)
    parser.add_argument('--mame-dir', required=True, type=Path)
    parser.add_argument('--mister-dir', required=True, type=Path)
    parser.add_argument('--mame-crop', required=True, type=crop, help='Logo-only rectangle in MAME native pixels')
    parser.add_argument('--mister-crop', required=True, type=crop, help='Same visible logo rectangle in MiSTer capture pixels')
    parser.add_argument('--core', required=True, help='Exact MiSTer NeoGeo core revision')
    parser.add_argument('--bios', required=True)
    parser.add_argument('--sdram', required=True)
    parser.add_argument('--system', required=True, choices=['aes', 'mvs'])
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    from PIL import Image, ImageChops
    digest = hashlib.sha256(args.neo.read_bytes()).hexdigest()
    if digest != NEO_HASH:
        parser.error('NEO does not match the pinned compact release')
    args.output.mkdir(parents=True, exist_ok=False)

    def image(path, box):
        with Image.open(path) as src:
            if box[0] < 0 or box[1] < 0 or box[2] > src.width or box[3] > src.height:
                raise ValueError(f'Crop outside image: {path}')
            return src.convert('RGB').crop(box).resize((256, 128), Image.Resampling.BILINEAR)

    def corr(a, b):
        a, b = list(a.convert('L').getdata()), list(b.convert('L').getdata())
        ma, mb = sum(a)/len(a), sum(b)/len(b)
        aa = sum((x-ma)**2 for x in a)
        bb = sum((y-mb)**2 for y in b)
        if aa == 0:
            raise ValueError('Reference logo region is flat')
        if bb == 0:
            return 0.0, math.sqrt(aa/len(a)), 0.0
        return (sum((x-ma)*(y-mb) for x,y in zip(a,b))/math.sqrt(aa*bb),
                math.sqrt(aa/len(a)), math.sqrt(bb/len(b)))

    report = {'neo_sha256': digest, 'core': args.core, 'bios': args.bios,
              'sdram': args.sdram, 'system': args.system, 'frames': {},
              'scope': 'Matched screenshot analysis only; not full startup or RTL qualification'}
    for phase, name in enumerate(('settled', 'highlight', 'reveal')):
        filename = f'title_{phase}.png'
        ref = image(args.mame_dir / filename, args.mame_crop)
        target = image(args.mister_dir / filename, args.mister_crop)
        score, ref_std, target_std = corr(ref, target)
        ratio = target_std / ref_std
        # Flat/near-flat target is a strong missing-image signal. Other
        # discrepancies require checking phase alignment and capture settings.
        if ratio < 0.10:
            status = 'SUSPECT_MISSING'
        elif score >= 0.95 and 0.5 <= ratio <= 2.0:
            status = 'MATCH'
        else:
            status = 'REVIEW'
        ref.save(args.output / f'{name}_mame.png')
        target.save(args.output / f'{name}_mister.png')
        ImageChops.difference(ref, target).save(args.output / f'{name}_diff.png')
        report['frames'][name] = {'status': status, 'luma_correlation': round(score, 6),
                                  'contrast_ratio': round(ratio, 6)}
    report['capture_status'] = ('MATCH' if all(f['status'] == 'MATCH' for f in report['frames'].values())
                                else 'REVIEW')
    (args.output / 'comparison.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))
    if report['capture_status'] != 'MATCH':
        raise SystemExit(1)


if __name__ == '__main__':
    main()

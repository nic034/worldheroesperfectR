"""Normalize user-supplied WH2, WHP and Neo Geo BIOS ZIPs for WHP R.
No source archive is modified; all checks precede output. No capture or art is fabricated.
"""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from zlib import crc32

WH2 = dict(zip(('p1','m1','s1','v1','v2','c1','c2','c3','c4','c5','c6'),
 (0x65a891d9,0x8fa3bc77,0xfcaeb3a4,0x8877e301,0xc1317ff4,0x21c6bb91,0xa3999925,0xb725a219,0x8d96425e,0xb20354af,0xb13d1de3)))
WHP = dict(zip(('p1','m1','s1','v1','v2','v3','c1','c2','c3','c4','c5','c6','c7','c8'),
 (0xafaa4702,0x28065668,0x174a880f,0x30cf2709,0xb6527edd,0x1908a7ce,0xcd30ed9b,0x10eed5ee,0x436d1b31,0xf9c8dd26,0x8e34a9f4,0xa43e4766,0x59d97215,0xfc092367)))
BIOS = {'uni-bios_4_0.rom':(('uni-bios.rom','uni-bios_4_0.rom'),0xa7aab458),
 '000-lo.lo':(('ng-lo.rom','000-lo.lo'),0x5a86cff2),
 'sp-s2.sp1':(('neo-geo.rom','sp-s2.sp1'),0x9036d879),
 'sfix.sfix':(('sfix.sfix','ng-sfix.rom'),0xc2ea0cfd),
 'sm1.sm1':(('ng-sm1.rom','sm1.sm1'),0x94416d67)}


def read(z, names, sizes):
    matches = [i for i in z.infolist() if Path(i.filename).name in names]
    if not matches or any(i.file_size not in sizes for i in matches):
        raise ValueError(f'{z.filename}: missing or wrong size: {names}')
    data = [z.read(i) for i in matches]
    if any(b != data[0] for b in data):
        raise ValueError(f'{z.filename}: conflicting aliases: {names}')
    return data[0]


def check(b, crc, name):
    if crc32(b) != crc:
        raise ValueError(f'{name}: CRC {crc32(b):08x}, expected {crc:08x}')
    return b


def games(path, game, expected):
    result = {}
    with ZipFile(path) as z:
        for key, crc in expected.items():
            base = '057' if game == 'wh2' else '090'
            prefix = '064' if game == 'whp' and (key == 'v2' or key.startswith('c') and key not in ('c1','c2')) else base
            name = f'{prefix}-{key}.{key}'
            size = 0x20000 if key in ('m1','s1') else 0x400000 if game == 'whp' and key in ('c1','c2') else 0x200000
            sizes = (size,0x400000) if game == 'whp' and key in ('c3','c4','c5','c6') else (size,)
            b = read(z,(name,f'{base}-{key}.rom'),sizes)
            if len(b) > size:
                if b[:size] != b[size:]:
                    raise ValueError(f'{name}: nonidentical duplicated halves')
                b = b[:size]
            if game == 'whp' and key in ('c1','c2') and crc32(b) != crc:
                b = b[0x200000:] + b[:0x200000]
            result[name] = check(b,crc,name)
    return result


def prepare(wh2, whp, bios, out):
    w2 = games(wh2,'wh2',WH2)
    wp = games(whp,'whp',WHP)
    with ZipFile(bios) as z:
        bioses = {name:check(read(z,aliases,(0x20000,)),crc,name) for name,(aliases,crc) in BIOS.items()}
    aes = {name:bioses[name] for name in ('uni-bios_4_0.rom','000-lo.lo')}
    sets = {'wh2.zip':w2,'whp.zip':wp,'neogeo.zip':bioses,'aes.zip':aes}
    # Do not overwrite user files or any existing work directory.
    out.mkdir(parents=True, exist_ok=False)
    for name, entries in sets.items():
        with ZipFile(out/name,'w',ZIP_DEFLATED) as z:
            for entry,data in entries.items(): z.writestr(entry,data)
        with ZipFile(out/name) as z:
            if z.testzip() is not None: raise ValueError(f'Output CRC failed: {name}')
    (out/'wh2').mkdir()
    for name,data in w2.items():
        (out/'wh2'/(name.split('.')[0]+'.rom')).write_bytes(data)
    report = {name:{n:{'size':len(b),'crc32':f'{crc32(b):08x}','sha1':hashlib.sha1(b).hexdigest()} for n,b in entries.items()} for name,entries in sets.items()}
    (out/'input_manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ('wh2','whp','bios','out'): p.add_argument(arg,type=Path)
    a = p.parse_args()
    print({name:len(entries) for name,entries in prepare(a.wh2,a.whp,a.bios,a.out).items()})

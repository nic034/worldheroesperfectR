#!/usr/bin/env python3
"""Update the existing December 20 IPS kit with the eight-byte Geolith fix.

The supplied original kit is pinned. Its base and C32 overlay are preserved
byte-for-byte: this tool never generates or extracts game ROM assets.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
OLD_KIT = '1f7f5ef348b357ba79c8cdeb55c9d23ca83ec4d081f12bf25f7b1cccbdba6439'
NEW_NEO = 'b7e97e1ff7183747e6770a31ffb29346f76850b87c5600f825cce6451f6716c3'
NEW_C32 = 'c85044f01811bc802bfb4343e487c09496764b226c0090c16a90d91cd8258b09'
DELTAS = {
    # P1 is word-swapped in the IPS file, unlike CPU-order addresses.
    'whpr-p1.p1': (('cdd0076b', 'c883ff8a8e0a0e1b09b658ebcc1339e668376731'),
                   ('bd4080e3', '2346eda2a47244a02acc4ffe07d310564bc7a2ad'),
                   {0x15198: 0xf0, 0x1e472: 2, 0x1e479: 17}),
    'whpr-m1.m1': (('381336d8', 'fa10f9d6c3b5400fc4e4ede8db9ff161f1bd09d2'),
                   ('13127a54', '37f674f59958b8cc93f673a4d28958ac3faada46'),
                   {0x003b: 0xcd, 0x003c: 0x53, 0x003e: 0x18,
                    0x003f: 0xdc, 0x0dbb: 0x3b}),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def ips_map(raw):
    """Expand only the small final program IPS files; keep last-write order."""
    assert raw[:5] == b'PATCH'
    pos = 5
    result = {}
    while True:
        off = raw[pos:pos + 3]
        pos += 3
        if off == b'EOF':
            assert pos == len(raw), 'unexpected size trailer'
            return result
        assert len(off) == 3
        address = int.from_bytes(off, 'big')
        size = int.from_bytes(raw[pos:pos + 2], 'big')
        pos += 2
        if size:
            data = raw[pos:pos + size]
            assert len(data) == size
            pos += size
        else:
            size = int.from_bytes(raw[pos:pos + 2], 'big')
            data = raw[pos + 2:pos + 3] * size
            assert size and len(data) == size
            pos += 3
        result.update((address + i, value) for i, value in enumerate(data))


def ips_sorted(values):
    out = bytearray(b'PATCH')
    addresses = sorted(values)
    i = 0
    while i < len(addresses):
        start = addresses[i]
        j = i + 1
        while j < len(addresses) and addresses[j] == addresses[j - 1] + 1 and j-i < 0xffff:
            j += 1
        assert start != 0x454f46
        out += start.to_bytes(3, 'big') + (j-i).to_bytes(2, 'big')
        out += bytes(values[a] for a in addresses[i:j])
        i = j
    return bytes(out) + b'EOF'


def repack(original, replacements):
    out = io.BytesIO()
    with ZipFile(io.BytesIO(original)) as src, ZipFile(out, 'w') as dst:
        assert set(replacements) <= set(src.namelist())
        for info in src.infolist():
            dst.writestr(info, replacements.get(info.filename, src.read(info.filename)))
    return out.getvalue()


def build(original, patcher):
    assert sha(original) == OLD_KIT, 'wrong historical IPS revision'
    with ZipFile(io.BytesIO(original)) as old:
        meta = json.loads(old.read('release.json'))
        base, final, overlay = (old.read(n) for n in ('base.zip', 'final.zip', 'neosd_c32.ips'))
        assert sha(base) == meta['base_sha256']
        assert sha(final) == meta['final_sha256']
        assert sha(overlay) == meta['neosd_c32']['ips_sha256']
        replacements = {}
        with ZipFile(io.BytesIO(final)) as stage:
            manifest = json.loads(stage.read('manifeste.json'))
            xml = stage.read('neogeo.xml')
            assert xml == old.read('neogeo.xml')
            for e in manifest:
                if e['cible'] not in DELTAS:
                    continue
                prev, new, delta = DELTAS[e['cible']]
                assert (e['cible_crc32'], e['cible_sha1']) == prev
                old_ips = stage.read(e['ips'])
                assert len(old_ips) == e['ips_taille']
                changes = ips_map(old_ips)
                changes.update(delta)
                new_ips = ips_sorted(changes)
                assert ips_map(new_ips) == changes
                replacements[e['ips']] = new_ips
                e.update(cible_crc32=new[0], cible_sha1=new[1], ips_taille=len(new_ips))
                for before, after in zip(prev, new):
                    assert xml.count(before.encode()) == 1
                    xml = xml.replace(before.encode(), after.encode())
            replacements['manifeste.json'] = (json.dumps(manifest, separators=(',', ':')) + '\n').encode()
            replacements['neogeo.xml'] = xml
        new_final = repack(final, replacements)
        meta.update(final_sha256=sha(new_final), neo_sha256=NEW_NEO)
        meta['neosd_c32']['neo_sha256'] = NEW_C32
        readme = old.read('README.txt') + (
            b'\nDecember 28 update: Geolith Z80 warm reset, MVS card saves and Zeus navigation.\n'
            b'Use Down from Hanzou to select Zeus; Up returns to Hanzou.\n'
            b'AES memory-card saves are retained; game-level card save UI is disabled on MVS.\n'
            b'For Geolith, use OUT/WHPR.neo rather than the NeoSD C32 export.\n'
        )
        result = repack(original, {
            'final.zip': new_final,
            'release.json': (json.dumps(meta, separators=(',', ':')) + '\n').encode(),
            'WHPR_Patcher.py': patcher,
            'neogeo.xml': xml,
            'README.txt': readme,
        })
    with ZipFile(io.BytesIO(result)) as new:
        assert new.testzip() is None
        assert new.read('base.zip') == base and new.read('neosd_c32.ips') == overlay
    return result, xml


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path, help='Pinned December 20 WHPR_IPS.zip')
    parser.add_argument('output', type=Path, help='New IPS archive')
    parser.add_argument('--xml', type=Path, required=True, help='Matching MAME XML')
    args = parser.parse_args()
    patched, xml = build(args.input.read_bytes(), (ROOT/'patches/WHPR_Patcher.py').read_bytes())
    args.output.write_bytes(patched)
    args.xml.write_bytes(xml)
    print('kit SHA-256:', sha(patched))


if __name__ == '__main__':
    main()

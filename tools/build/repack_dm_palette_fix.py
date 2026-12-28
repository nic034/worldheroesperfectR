#!/usr/bin/env python3
"""Apply the in-place DM palette guard to the pinned December 28 IPS kit.
Only the existing final P1 IPS is changed. No ROM files or artwork required.
"""
import argparse
import io
import json
from pathlib import Path
from zipfile import ZipFile
from repack_geolith_fix import ips_map, ips_sorted, repack, sha

ROOT = Path(__file__).resolve().parents[2]
OLD_KIT = '43fe0eea303828cac7fdd6e49dfd555fcb4ba9c5b3b90f627d30787691f57120'
NEO = '8358984488a2a5044a9dc93b3ed2a0b664d561be9f31812392395196cec5a035'
C32 = '62c7d95077034d8dcd32a630d3c97bb1c2d43549f0360e6e5b5760784ce23d0b'
OLD_ID = ('bd4080e3', '2346eda2a47244a02acc4ffe07d310564bc7a2ad')
NEW_ID = ('aaf8adcf', '4b7ef98bc66f1cb06d1e885a437a10591691a628')
ADDRESS = 0x111cc
OLD = bytes.fromhex('4a2e30b0 66000074 4aae3040 6700006a 526e304a 302e304a b06e3048 6500005a')
NEW = bytes.fromhex('4a2edf02 6674 4a2e30b0 666e 4aae3040 6766 526e304a 302e304a b06e3048 6558')


def build(original, patcher):
    assert sha(original) == OLD_KIT, 'wrong pinned predecessor'
    with ZipFile(io.BytesIO(original)) as old:
        meta = json.loads(old.read('release.json'))
        base, final, overlay = (old.read(n) for n in ('base.zip', 'final.zip', 'neosd_c32.ips'))
        assert sha(base) == meta['base_sha256'] and sha(final) == meta['final_sha256']
        assert sha(overlay) == meta['neosd_c32']['ips_sha256']
        with ZipFile(io.BytesIO(final)) as stage:
            entries = json.loads(stage.read('manifeste.json'))
            entry = next(e for e in entries if e['cible'] == 'whpr-p1.p1')
            assert (entry['cible_crc32'], entry['cible_sha1']) == OLD_ID
            old_ips = stage.read(entry['ips']); assert len(old_ips) == entry['ips_taille']
            changes = ips_map(old_ips)
            # CPU addresses are big-endian; the final IPS uses word-swapped P1.
            assert len(OLD) == len(NEW) == 32
            delta = {(ADDRESS+i)^1: b for i,b in enumerate(NEW) if b != OLD[i]}
            assert len(delta) == 27
            for i, b in enumerate(OLD):
                address = (ADDRESS+i)^1
                if address in changes:
                    assert changes[address] == b, 'pre-existing P1 overlay differs'
            changes.update(delta)
            new_ips = ips_sorted(changes)
            assert ips_map(new_ips) == changes
            entry.update(cible_crc32=NEW_ID[0], cible_sha1=NEW_ID[1], ips_taille=len(new_ips))
            xml = stage.read('neogeo.xml'); assert xml == old.read('neogeo.xml')
            for previous, new in zip(OLD_ID, NEW_ID):
                assert xml.count(previous.encode()) == 1
                xml = xml.replace(previous.encode(), new.encode())
            new_final = repack(final, {entry['ips']:new_ips, 'neogeo.xml':xml,
                'manifeste.json':(json.dumps(entries,separators=(',',':'))+'\n').encode()})
        meta.update(final_sha256=sha(new_final), neo_sha256=NEO)
        meta['neosd_c32']['neo_sha256'] = C32
        result = repack(original, {'final.zip':new_final, 'neogeo.xml':xml,
            'release.json':(json.dumps(meta,separators=(',',':'))+'\n').encode(),
            'WHPR_Patcher.py':patcher, 'README.txt':old.read('README.txt') +
            b'\nDecember 28 palette update: prevent native WHP palette-animation writes in active Death Match; normal-mode animation is retained.\n'})
    with ZipFile(io.BytesIO(result)) as new:
        assert new.testzip() is None
        assert new.read('base.zip') == base and new.read('neosd_c32.ips') == overlay
    return result, xml


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',type=Path); parser.add_argument('output',type=Path)
    parser.add_argument('--xml',type=Path,required=True)
    args=parser.parse_args()
    kit, xml=build(args.input.read_bytes(),(ROOT/'patches/WHPR_Patcher.py').read_bytes())
    args.output.write_bytes(kit); args.xml.write_bytes(xml)
    print('kit SHA-256:',sha(kit))

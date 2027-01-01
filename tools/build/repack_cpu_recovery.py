#!/usr/bin/env python3
"""Repack the pinned IPS kit with the independently tested bounded CPU get-up delta.

Uses the owner's locally reconstructed standard set to check the old bytes
and calculate identities. No source ROM, BIOS, asset or full ROM is bundled.
"""
import argparse
import io
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile
from repack_geolith_fix import ips_map, ips_sorted, repack, sha
from cpu_recovery import cpu_program
import zlib

OLD_KIT='afac4ad772dcd0c843c3c229276f9915afa35807cdd5ee0cf2f5323f65caafbf'
OLD_NEO='9d8481cb67549ca3c69f1538cee7ac951946b871cd06374be0c957b4c3edb246'
NEW_NEO='f00f9c1cf973ffdb5304abac2b4908763909a0b97201b15aa772c07dcf1a8490'
NEW_C32='d9b06588724d0aed6d3e413506c8f61c11972648f4f6cf311eab4d42df6c317b'
OLD_IDS={'whpr-p1.p1':('f0403fe9','4917cfc9880dabc81c72e8aa3fc606c4c75397a8'),
         'whpr-p2.p2':('44796b15','03419cd4d43477cd29410c7c775d2bccc9d01999')}
NEW_IDS={'whpr-p1.p1':('97b460ba','253e13821457b35aa369d0a729721b690f746f00'),
         'whpr-p2.p2':('e823f7a9','f3a6c4ea8743c1ce97fbd4d5e712e1350f539141')}

def identity(data):return f'{zlib.crc32(data):08x}',hashlib.sha1(data).hexdigest()

def word_swap(b):
    out=bytearray(len(b));out[::2]=b[1::2];out[1::2]=b[::2];return bytes(out)


def prepare(old,stock_set):
    if not __debug__:raise ValueError('Run without -O')
    assert sha(old)==OLD_KIT
    with ZipFile(stock_set) as z:
        blocks=[z.read(n) for n in OLD_IDS]
    assert all(identity(b)==OLD_IDS[n] for n,b in zip(OLD_IDS,blocks))
    p=word_swap(cpu_program(word_swap(b''.join(blocks))))
    updated=[p[:0x200000],p[0x200000:]]
    assert all(identity(b)==NEW_IDS[n] for n,b in zip(OLD_IDS,updated))
    assert [sum(a!=b for a,b in zip(x,y)) for x,y in zip(blocks,updated)]==[68,50]
    with ZipFile(io.BytesIO(old)) as z:
        meta=json.loads(z.read('release.json'));base=z.read('base.zip');final=z.read('final.zip');overlay=z.read('neosd_c32.ips')
        assert meta['neo_sha256']==OLD_NEO and sha(final)==meta['final_sha256'] and sha(base)==meta['base_sha256']
        assert sha(overlay)==meta['neosd_c32']['ips_sha256'] and sha(blocks[1])==meta['neosd_c32']['p2_sha256']
        with ZipFile(io.BytesIO(final)) as stage:
            entries=json.loads(stage.read('manifeste.json'));xml=stage.read('neogeo.xml'); replacements={}
            assert xml==z.read('neogeo.xml')
            for i,(name,oldid) in enumerate(OLD_IDS.items()):
                e=next(e for e in entries if e['cible']==name);assert (e['cible_crc32'],e['cible_sha1'])==oldid
                patch=stage.read(e['ips']);assert len(patch)==e['ips_taille'];changes=ips_map(patch)
                delta={pos:y for pos,(x,y) in enumerate(zip(blocks[i],updated[i])) if x!=y}
                assert all(pos not in changes or changes[pos]==blocks[i][pos] for pos in delta)
                if i==1:assert not set(delta).intersection(ips_map(overlay)), 'CPU recovery overlaps C32 relocation'
                changes.update(delta);new_ips=ips_sorted(changes);assert ips_map(new_ips)==changes
                replacements[e['ips']]=new_ips;e.update(cible_crc32=NEW_IDS[name][0],cible_sha1=NEW_IDS[name][1],ips_taille=len(new_ips))
                for a,b in zip(oldid,NEW_IDS[name]):
                    assert xml.count(a.encode())==1;xml=xml.replace(a.encode(),b.encode())
            replacements.update({'neogeo.xml':xml,'manifeste.json':(json.dumps(entries,separators=(',',':'))+'\n').encode()})
            final2=repack(final,replacements)
        meta.update(final_sha256=sha(final2),neo_sha256=NEW_NEO)
        meta['neosd_c32'].update(neo_sha256=NEW_C32,p2_sha256=sha(updated[1]))
        readme=z.read('README.txt')+b'\nJanuary 1 R18: bounded CPU recovery correction.\n'
    return {'final.zip':final2,'release.json':(json.dumps(meta,separators=(',',':'))+'\n').encode(),'neogeo.xml':xml,'README.txt':readme},meta


def build(old,stock_set,patcher):
    files,meta=prepare(old,stock_set);files['WHPR_Patcher.py']=patcher
    result=repack(old,files)
    with ZipFile(io.BytesIO(result)) as new, ZipFile(io.BytesIO(old)) as prev:
        assert new.testzip() is None
        assert all(new.read(n)==prev.read(n) for n in ('base.zip','neosd_c32.ips'))
    return result,files['neogeo.xml'],meta


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('old',type=Path);ap.add_argument('stock_set',type=Path);ap.add_argument('output',type=Path);ap.add_argument('--patcher',type=Path,required=True);ap.add_argument('--xml',type=Path,required=True);args=ap.parse_args()
    result,xml,meta=build(args.old.read_bytes(),args.stock_set,args.patcher.read_bytes());args.output.write_bytes(result);args.xml.write_bytes(xml);print(json.dumps(meta,indent=2));print('kit SHA-256:',sha(result))

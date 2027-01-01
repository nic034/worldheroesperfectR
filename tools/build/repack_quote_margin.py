#!/usr/bin/env python3
"""Repack the pinned IPS kit with the independently tested 96-byte margin delta.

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
from quote_margin import quote_program
import zlib

OLD_KIT='a23a14c2dcfd244888130c17652c40b80ac07c810a79d5df7e234e0267eb46da'
OLD_NEO='8358984488a2a5044a9dc93b3ed2a0b664d561be9f31812392395196cec5a035'
NEW_NEO='9d8481cb67549ca3c69f1538cee7ac951946b871cd06374be0c957b4c3edb246'
NEW_C32='19548b9bc07b9da67bca11ecd3754cefdcdb517c72610e7943c938a8e06fa93f'
OLD_IDS={'whpr-p1.p1':('aaf8adcf','4b7ef98bc66f1cb06d1e885a437a10591691a628'),
         'whpr-p2.p2':('df972c94','d242ef038acb29d8e8612ccccdeb686529bf95e2')}
NEW_IDS={'whpr-p1.p1':('f0403fe9','4917cfc9880dabc81c72e8aa3fc606c4c75397a8'),
         'whpr-p2.p2':('44796b15','03419cd4d43477cd29410c7c775d2bccc9d01999')}

def identity(data):return f'{zlib.crc32(data):08x}',hashlib.sha1(data).hexdigest()

def word_swap(b):
    out=bytearray(len(b));out[::2]=b[1::2];out[1::2]=b[::2];return bytes(out)


def prepare(old,stock_set):
    if not __debug__:raise ValueError('Run without -O')
    assert sha(old)==OLD_KIT
    with ZipFile(stock_set) as z:
        blocks=[z.read(n) for n in OLD_IDS]
    assert all(identity(b)==OLD_IDS[n] for n,b in zip(OLD_IDS,blocks))
    p=word_swap(quote_program(word_swap(b''.join(blocks))))
    updated=[p[:0x200000],p[0x200000:]]
    assert all(identity(b)==NEW_IDS[n] for n,b in zip(OLD_IDS,updated))
    assert [sum(a!=b for a,b in zip(x,y)) for x,y in zip(blocks,updated)]==[16,80]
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
                if i==1:assert not set(delta).intersection(ips_map(overlay)), 'Quote margin overlaps C32 relocation'
                changes.update(delta);new_ips=ips_sorted(changes);assert ips_map(new_ips)==changes
                replacements[e['ips']]=new_ips;e.update(cible_crc32=NEW_IDS[name][0],cible_sha1=NEW_IDS[name][1],ips_taille=len(new_ips))
                for a,b in zip(oldid,NEW_IDS[name]):
                    assert xml.count(a.encode())==1;xml=xml.replace(a.encode(),b.encode())
            replacements.update({'neogeo.xml':xml,'manifeste.json':(json.dumps(entries,separators=(',',':'))+'\n').encode()})
            final2=repack(final,replacements)
        meta.update(final_sha256=sha(final2),neo_sha256=NEW_NEO)
        meta['neosd_c32'].update(neo_sha256=NEW_C32,p2_sha256=sha(updated[1]))
        readme=z.read('README.txt')+b'\nJanuary 1 R17: isolated victory-dialogue right margin correction (96 data bytes); no cadence/raster code changes.\n'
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

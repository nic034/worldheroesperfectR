#!/usr/bin/env python3
"""Build a WHPR IPS kit from the verified stock-base IPS pack."""
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import argparse
import io
import sys
import tempfile
from zipfile import ZipInfo

from mkips import ips_create

PATCH_DIR = Path(__file__).resolve().parents[2] / 'patches'
sys.path.insert(0, str(PATCH_DIR))
import WHPR_Patcher as patcher

M=1<<20
BASE_SHA='073e06cef9055be58427e12468ebf06a8b6e27af064a5235316ada67148d1cf6'
NEO_SHA='b13404f33d57010e0d5f7d99f53cfa37c36cc6ca87c6451ba76bd007968162d9'
P1_CHANGES=[(534806,9),(876124,26)]

def recipe_parts():
    parts={'p1':[['090-p1.p1',M,M],['090-p1.p1',0,M]], 'p2':[['dm-p2.p2',0,7*M]], 's1':[['090-s1.s1',0,0x20000]], 'm1':[['dm-m1.m1',0,0x40000]]}
    for i,name in enumerate(['090-v1.v1','064-v2.v2','090-v3.v3','dm-v4.v4'],1):parts[f'v{i}']=[[name,0,2*M]]
    for i in range(1,3):parts[f'c{i}']=[[f'090-c{i}.c{i}',0,4*M]]
    for i in range(3,5):parts[f'c{i}']=[[f'064-c{i}.c{i}',0,2*M],[f'dm-c{i+6}.c{i+6}',0,0x8d00]]
    for i in range(5,9):parts[f'c{i}']=[[f'064-c{i}.c{i}',0,2*M]]
    for i in range(9,11):parts[f'c{i}']=[[f'wh2-c{i-8}.c{i-8}',0,0x80000],[None,0,0x180000],[f'wh2-c{i-6}.c{i-6}',0,M]]
    for i in range(11,13):parts[f'c{i}']=[[f'wh2-c{i-6}.c{i-6}',0,2*M]]
    for i in range(13,17):parts[f'c{i}']=[]
    return parts

def build(base, xml, output):
    base_data=Path(base).read_bytes()
    if hashlib.sha256(base_data).hexdigest()!=BASE_SHA:
        raise ValueError('Use the original private stock-base IPS archive matching BASE_SHA')
    data=patcher.standard_mame_xml(Path(xml).read_bytes()); parts=recipe_parts(); entries=[]; files=[]
    for r in ET.fromstring(data).iter('rom'):
        name=r.get('name'); key=name.split('.')[1]; size=int(r.get('size'),0); slices=parts[key]; n=sum(p[2] for p in slices)
        e={'cible':name,'cible_taille':size,'cible_crc32':r.get('crc'),'cible_sha1':r.get('sha1'),'source':'source-parts','ips':None,'source_parts':slices}
        if n>size:raise ValueError('Source too long')
        if key == "p1":
            if r.get("sha1") != "0c60aa6a477567903a8ee5aaac3483377d5791f5":
                raise ValueError("Expected release P1 XML")
            patch = b"PATCH" + b"".join(o.to_bytes(3,"big") + b"\x00\x01" + bytes([v]) for o,v in P1_CHANGES) + b"EOF"
            e.update(ips=name+".ips",ips_taille=len(patch));files.append((e["ips"],patch))
        elif key == "p2":
            if r.get("sha1") != "3d67d32c7e222480e18bd33f6fe61b45c95fbf7c":
                raise ValueError("Expected corrected P2 XML")
            changes = [(0x42b70,0x96),(0x42b88,0x96),(0x42bbe,0x96),(0x42bc2,0xf0),(0x42c52,0x9c),(0x42c6a,0x9c),(0x42ca0,0x9c),(0x42ca4,0xf0)]
            patch = b"PATCH" + b"".join(o.to_bytes(3,"big") + b"\x00\x01" + bytes([v]) for o,v in changes) + b"EOF"
            e.update(ips=name+".ips",ips_taille=len(patch));files.append((e["ips"],patch))
        elif n<size:
            # A normal IPS literal at the final byte causes zero-filled expansion.
            patch=b'PATCH'+(size-1).to_bytes(3,'big')+b'\x00\x01\x00EOF'
            e.update(ips=name+'.ips',ips_taille=len(patch));files.append((e['ips'],patch))
        entries.append(e)
    if len(entries)!=24:raise ValueError('Expected 24 components')
    def encode(x):return (json.dumps(x,separators=(',',':'))+'\n').encode()
    files += [('manifeste.json',encode(entries)),('neogeo.xml',data),('vide.bin',b'')]
    mem=io.BytesIO()
    with ZipFile(mem,'w',ZIP_DEFLATED) as z:
        for name,raw in files:z.writestr(name,raw)
    final_data=mem.getvalue()
    meta={'format':'whpr-stock-v1','base_sha256':BASE_SHA,'final_sha256':hashlib.sha256(final_data).hexdigest(),'neo_sha256':NEO_SHA}
    with ZipFile(output,'x',ZIP_DEFLATED) as z:
        z.writestr('base.zip',base_data)
        z.writestr('final.zip',final_data)
        z.writestr('release.json',encode(meta))
    print(hashlib.sha256(Path(output).read_bytes()).hexdigest())


def json_bytes(value):
    return (json.dumps(value, separators=(',', ':')) + '\n').encode()


def write_members(zipfile, files):
    for name, data in files:
        entry = ZipInfo(name)
        entry.compress_type = ZIP_DEFLATED
        zipfile.writestr(entry, data)


def build_release(base, stock, target, xml, output):
    base_data = base.read_bytes()
    if hashlib.sha256(base_data).hexdigest() != BASE_SHA:
        with ZipFile(io.BytesIO(base_data)) as outer:
            patcher.unique(outer)
            base_data = outer.read('base.zip')
    if hashlib.sha256(base_data).hexdigest() != BASE_SHA:
        raise ValueError('Stock-base IPS SHA-256 mismatch')

    xml_data = xml.read_bytes()
    identities, ordered = patcher.layout(xml_data)
    xml_data = patcher.standard_mame_xml(xml_data)
    with ZipFile(stock) as stock_zip, ZipFile(io.BytesIO(base_data)) as base_zip:
        intermediate = patcher.stock_stage(stock_zip, base_zip, report=lambda message: None)
    with ZipFile(target) as target_zip:
        if patcher.unique(target_zip) != set(identities):
            raise ValueError('Target ZIP and MAME XML contain different members')
        result = {name: target_zip.read(name) for name in identities}

    entries = []
    files = []
    parts = recipe_parts()
    for name, (size, crc, sha1) in identities.items():
        target_data = result[name]
        if patcher.identity(target_data) != (size, crc, sha1):
            raise ValueError('Target ZIP and MAME XML hash mismatch: ' + name)
        slices = parts[name.split('.')[-1]]
        if name == 'whpr-p2.p2' and size == 6*M:
            slices = [['dm-p2.p2', 0, size]]
        source = patcher.source_from_parts(intermediate, slices, size)
        entry = {
            'cible': name, 'cible_taille': size, 'cible_crc32': crc, 'cible_sha1': sha1,
            'source': 'source-parts', 'ips': None, 'source_parts': slices,
        }
        if source != target_data:
            if target_data.startswith(source) and not any(memoryview(target_data)[len(source):]):
                # Expand an unchanged component with the standard IPS zero fill.
                delta = b'PATCH' + (size-1).to_bytes(3, 'big') + b'\x00\x01\x00EOF'
            else:
                delta = ips_create(source, target_data)
            if patcher.apply_ips(source, delta) != target_data:
                raise ValueError('IPS round trip failed: ' + name)
            entry.update(ips=name+'.ips', ips_taille=len(delta))
            files.append((entry['ips'], delta))
        entries.append(entry)

    final_buffer = io.BytesIO()
    with ZipFile(final_buffer, 'w') as final_zip:
        write_members(final_zip, [*files, ('manifeste.json', json_bytes(entries)),
                                  ('neogeo.xml', xml_data), ('vide.bin', b'')])
    final_data = final_buffer.getvalue()
    with tempfile.TemporaryDirectory(prefix='whpr-neo-') as tmp:
        neo_hash = patcher.make_neo(Path(tmp)/'WHPR.neo', result, ordered, expected_hash=None)
    metadata = {
        'format': 'whpr-stock-v1', 'base_sha256': BASE_SHA,
        'final_sha256': hashlib.sha256(final_data).hexdigest(), 'neo_sha256': neo_hash,
    }
    patcher.enforce_release(output, result, xml_data, metadata, report=print)

    readme = (
        'World Heroes Perfect R IPS kit\n\n'
        'Keep this file named WHPR_IPS.zip. Extract WHPR_Patcher.py beside it.\n'
        'Leave base.zip, final.zip and release.json inside the kit.\n'
        'Use Python 3.9 or later and supply your original WHP ROM ZIP.\n'
        'The patcher detects version A (legacy dump) or version B (MAME dump) by ROM contents.\n'
        'Run WHPR_Patcher.py to open the GUI, or use:\n'
        '  python WHPR_Patcher.py --apply /path/to/WHP.zip\n\n'
        'PASS verifies 24 ROM components, the XML and WHPR.neo.\n'
        'Find whpdm.zip, neogeo.xml and WHPR.neo in OUT next to the script.\n'
        'For MAME, keep whpdm.zip and neogeo.xml together and supply your own BIOS.\n'
        'For MiSTer FPGA, copy OUT/WHPR.neo to games/NeoGeo and load it with the Neo Geo core.\n'
        'Do not use the NeoSD C32 export on MiSTer.\n'
        'For a compatible BackBit Platinum MVS build, enable BackBit export or add --backbit.\n'
        'Extract WHPR_BackBit.zip into a game folder on the BackBit microSD card.\n'
        'For the compact Darksoft Neo Geo Multi build, enable Darksoft export or add --darksoft.\n'
        'Extract the whpr folder from WHPR_Darksoft.zip into games on the Darksoft microSD card.\n'
    ).encode()
    with ZipFile(output, 'x') as kit:
        write_members(kit, [('base.zip', base_data), ('final.zip', final_data),
                            ('release.json', json_bytes(metadata)),
                            ('WHPR_Patcher.py', (PATCH_DIR/'WHPR_Patcher.py').read_bytes()),
                            ('neogeo.xml', xml_data), ('README.txt', readme)])
    print('Kit SHA-256', hashlib.sha256(output.read_bytes()).hexdigest())
    print('NEO SHA-256', neo_hash)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('base', type=Path, help='Verified stock-base IPS ZIP or previous complete kit')
    p.add_argument('xml', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--stock', type=Path, help='Owner-supplied original WHP.zip')
    p.add_argument('--target', type=Path, help='Verified normalized whpdm.zip')
    a=p.parse_args()
    if (a.stock is None) != (a.target is None):
        p.error('--stock and --target must be given together')
    if a.target is None:
        build(a.base,a.xml,a.output)
    else:
        build_release(a.base,a.stock,a.target,a.xml,a.output)

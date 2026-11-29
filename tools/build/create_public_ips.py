#!/usr/bin/env python3
"""Create the source-only WHP R normalized IPS migration bundle. No ROM bytes are stored in the IPS files."""
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_STORED
import argparse

M=1<<20
SOURCE_SHA='b801cdb6532dfdb288198789feb647f8d85bc59196d20fcd676edcdeb96c1f4b'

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

def build(xml, output):
    data=Path(xml).read_bytes(); parts=recipe_parts(); entries=[]; files=[]
    for r in ET.fromstring(data).iter('rom'):
        name=r.get('name'); key=name.split('.')[1]; size=int(r.get('size'),0); slices=parts[key]; n=sum(p[2] for p in slices)
        e={'cible':name,'cible_taille':size,'cible_crc32':r.get('crc'),'cible_sha1':r.get('sha1'),'source':'source-parts','ips':None,'source_parts':slices}
        if n>size:raise ValueError('Source too long')
        if key == "p2":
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
    files += [('manifeste.json',encode(entries)),('source.json',encode({'format':'whpr-source-parts-v1','sha256':SOURCE_SHA})),('neogeo.xml',data),('vide.bin',b'')]
    with ZipFile(output,'x',ZIP_STORED) as z:
        for name,raw in files:
            info=ZipInfo(name);info.create_system=0;info.external_attr=0x01800000;z.writestr(info,raw)
    print(hashlib.sha256(Path(output).read_bytes()).hexdigest())

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('xml');p.add_argument('output');a=p.parse_args();build(a.xml,a.output)

#!/usr/bin/env python3
"""Build the full private WHPR IPS bundle from the separately supplied stock-base IPS pack."""
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import argparse
import io

M=1<<20
BASE_SHA='073e06cef9055be58427e12468ebf06a8b6e27af064a5235316ada67148d1cf6'
NEO_SHA='d652bf829dcc2e1f0be6058e6b36df7b5b6d355cd210e8d5d3d218683c448514'
P1_CHANGES=[(68608,57),(68609,16),(68610,16),(68612,136),(68613,253),(317406,22),(317407,116),(317408,4),(317409,114),(317410,60),(317411,52),(317413,101),(317414,185),(317415,78),(317416,0),(317417,0),(317418,212),(317419,210),(317420,31),(317421,36),(317422,223),(317423,76),(496722,8),(496770,8),(496818,8),(496868,8),(693182,0),(719073,7),(806158,1)]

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
    data=Path(xml).read_bytes(); parts=recipe_parts(); entries=[]; files=[]
    for r in ET.fromstring(data).iter('rom'):
        name=r.get('name'); key=name.split('.')[1]; size=int(r.get('size'),0); slices=parts[key]; n=sum(p[2] for p in slices)
        e={'cible':name,'cible_taille':size,'cible_crc32':r.get('crc'),'cible_sha1':r.get('sha1'),'source':'source-parts','ips':None,'source_parts':slices}
        if n>size:raise ValueError('Source too long')
        if key == "p1":
            if r.get("sha1") != "f6fc2dd9e98cafe3759770242c53351464aa9eed":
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

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('base',help='Private stock-base IPS ZIP from WHPR_Patcher_Kit_Ryoko.zip')
    p.add_argument('xml');p.add_argument('output')
    a=p.parse_args();build(a.base,a.xml,a.output)

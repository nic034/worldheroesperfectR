#!/usr/bin/env python3
"""Create a verified local IPS bundle from an owner-supplied source ZIP.
Supports stock WHP or the exact pre-normalization WHPDM ZIP. Do not publish ROM data.
"""
import argparse
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from zlib import crc32

LIMIT=1<<24
EOF_OFFSET=0x454f46
MAX=0xffff

def read_zip(path):
    with ZipFile(path) as z:
        entries=[i for i in z.infolist() if not i.is_dir()]
        if len({i.filename for i in entries})!=len(entries) or any(i.file_size>LIMIT for i in entries) or z.testzip() is not None:
            raise ValueError('Invalid source ZIP')
        return {i.filename:z.read(i) for i in entries}

def identity(b):
    return len(b), f'{crc32(b):08x}', hashlib.sha1(b).hexdigest()

def create_ips(src,dst):
    if max(len(src),len(dst))>=LIMIT: raise ValueError('IPS size limit')
    out=bytearray(b'PATCH')
    def literal(a,b):
        while a<b:
            if a==EOF_OFFSET: a-=1
            end=min(b,a+MAX)
            out.extend(a.to_bytes(3,'big')+(end-a).to_bytes(2,'big')+dst[a:end]);a=end
    def emit(a,b):
        cursor=a
        for match in re.finditer(rb'([\s\S])\1{8,}',dst[a:b]):
            x,y=a+match.start(),a+match.end();literal(cursor,x)
            while x<y:
                if x==EOF_OFFSET: literal(x,x+1);x+=1;continue
                n=min(y-x,MAX)
                if n<9: literal(x,x+n)
                else: out.extend(x.to_bytes(3,'big')+b'\0\0'+n.to_bytes(2,'big')+dst[x:x+1])
                x+=n
            cursor=y
        literal(cursor,b)
    common=min(len(src),len(dst));i=0
    while i<common:
        if src[i]==dst[i]:i+=1;continue
        start=last=i
        while i<common and (src[i]!=dst[i] or i-last<=5):
            if src[i]!=dst[i]:last=i
            i+=1
        emit(start,last+1)
    if len(dst)>common:emit(common,len(dst))
    out.extend(b'EOF')
    if len(dst)<len(src):out.extend(len(dst).to_bytes(3,'big'))
    return bytes(out)

def apply_ips(src,patch):
    assert patch[:5]==b'PATCH';out=bytearray(src);i=5
    while True:
        field=patch[i:i+3];i+=3
        if field==b'EOF':
            if len(patch)-i==3:
                n=int.from_bytes(patch[i:],'big');out=out[:n]+bytes(max(0,n-len(out)))
            elif len(patch)!=i:raise ValueError('Invalid EOF')
            return bytes(out)
        if len(field)!=3:raise ValueError('Missing EOF')
        o=int.from_bytes(field,'big');n=int.from_bytes(patch[i:i+2],'big');i+=2
        if n:b=patch[i:i+n];i+=n
        else:n=int.from_bytes(patch[i:i+2],'big');b=patch[i+2:i+3]*n;i+=3
        if len(b)!=n or o+n>LIMIT:raise ValueError('Bad IPS record')
        if o+n>len(out):out.extend(bytes(o+n-len(out)))
        out[o:o+n]=b

def make(source,target,xml,output):
    src,dst=read_zip(source),read_zip(target); xml_data=Path(xml).read_bytes()
    expected={r.get('name'):(r.get('crc'),r.get('sha1'),int(r.get('size'),0)) for r in ET.fromstring(xml_data).iter('rom') if r.get('name')}
    if set(dst)!=set(expected) or len(dst)!=24:raise ValueError('Expected normalized 24-member set')
    count={}
    for b in src.values():count[identity(b)[1]]=count.get(identity(b)[1],0)+1
    # Prefer unmodified matching components, then known sparse-source counterparts.
    legacy={'p1':'090-p1.p1','p2':'dm-p2.p2','s1':'090-s1.s1','m1':'dm-m1.m1','v4':'dm-v4.v4',
            **{f'v{i}':f'090-v{i}.v{i}' for i in range(1,4)},
            **{f'c{i}':f'090-c{i}.c{i}' for i in (1,2)},
            **{f'c{i}':f'064-c{i}.c{i}' for i in range(3,9)},
            'c9':'wh2-c1.c1','c10':'wh2-c2.c2','c11':'wh2-c5.c5','c12':'wh2-c6.c6'}
    entries=[]
    with ZipFile(output,'x',ZIP_DEFLATED) as z:
        for name,b in dst.items():
            size,crc,sha=identity(b)
            if expected[name]!=(crc,sha,size):raise ValueError('Target XML mismatch: '+name)
            key=name.split('.')[0].split('-')[-1]
            candidates=[n for n,a in src.items() if a==b and count[identity(a)[1]]==1]
            if not candidates:
                preferred=legacy.get(key,'');stem=preferred.split('.')[0]
                candidates=[n for n,a in src.items() if stem and Path(n).name.split('.')[0]==stem and count[identity(a)[1]]==1]
            if not candidates and key in ('p2','m1','v4'):
                base={'p2':'p1','m1':'m1','v4':'v4'}[key]
                candidates=[n for n,a in src.items() if re.fullmatch(r'090-'+base+r'\.[^.]+',Path(n).name) and count[identity(a)[1]]==1]
            n=candidates[0] if candidates else None; a=src[n] if n else b''
            e=dict(cible=name,cible_taille=size,cible_crc32=crc,cible_sha1=sha,source=n or '(fichier vide)',ips=None)
            if a!=b:
                raw=create_ips(a,b)
                if apply_ips(a,raw)!=b:raise ValueError('IPS roundtrip failed: '+name)
                patch=name+'.ips';z.writestr(patch,raw);e.update(source_crc32=identity(a)[1],ips=patch,ips_taille=len(raw))
            elif n is None:raise ValueError('Unexpected empty target')
            entries.append(e)
        z.writestr('manifeste.json',json.dumps(entries,indent=2)+'\n');z.writestr('neogeo.xml',xml_data);z.writestr('vide.bin',b'')
    print(f'PASS {len(entries)} components; {sum(e["ips"] is not None for e in entries)} IPS records/files; source SHA256 {hashlib.sha256(Path(source).read_bytes()).hexdigest()}')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('source','target','xml','output'):p.add_argument(name,type=Path)
    a=p.parse_args();make(a.source,a.target,a.xml,a.output)

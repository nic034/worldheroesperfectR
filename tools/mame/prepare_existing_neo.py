#!/usr/bin/env python3
"""Map an owner's existing, complete compact NEO image into a local MAME test set.

This is a lossless container conversion, not a patcher or release builder.
No external assets, bytes, ROMs or BIOS are fetched or generated. The input
NEO hash is mandatory, and every region must round-trip byte for byte.
Keep the output outside Git. A C32 representation is not the standard set.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import xml.etree.ElementTree as ET
import zipfile
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'build'))
from export_rom import linear, read_set  # existing verified region mapper

SIZES=(0x800000,0x20000,0x40000,0x800000,0,0x4000000)
REGIONS=('maincpu','fixed','audiocpu','ymsnd:adpcma','unused','sprites')


def require(condition,reason):
    if not condition: raise ValueError(reason)


def sha(data): return hashlib.sha256(data).hexdigest()


def convert(neo,template,expected_hash,output):
    raw=neo.read_bytes();source_hash=sha(raw)
    require(source_hash==expected_hash.lower(),'existing NEO SHA-256 mismatch')
    require(len(raw)>=4096 and raw[:4]==b'NEO\x01','not a complete NEO image')
    sizes=struct.unpack_from('<6I',raw,4)
    require(sizes==SIZES and len(raw)==4096+sum(sizes),'unexpected compact NEO region sizes or trailing data')
    regions={};pos=4096
    for name,size in zip(REGIONS,sizes): regions[name]=raw[pos:pos+size];pos+=size
    xml=template.read_bytes();root=ET.fromstring(xml)
    sw=root.findall('software');require(len(sw)==1 and sw[0].get('name')=='whpdm','expected dedicated software list')
    areas=root.findall('software/part/dataarea');require(len(areas)==5 and {a.get('name') for a in areas}==set(REGIONS)-{'unused'},'unexpected data areas')
    data={};changed=[]
    for area in areas:
        name=area.get('name');block=regions[name];total=0
        require(len(block)==int(area.get('size'),0),'region size mismatch: '+name)
        for r in area.findall('rom'):
            fn=r.get('name');require(fn and fn not in data and Path(fn).name==fn,'invalid/duplicate member')
            flag=r.get('loadflag');expected_flag='load16_byte' if name=='sprites' else 'load16_word_swap' if name=='maincpu' else None
            require(flag==expected_flag,'unexpected load flag: '+fn)
            offset=int(r.get('offset'),0);size=int(r.get('size'),0);step=2 if flag=='load16_byte' else 1
            require(offset>=0 and size>0 and offset+(size-1)*step<len(block),'member outside existing region: '+fn)
            val=block[offset:offset+size*step:step];require(len(val)==size,'member size mismatch: '+fn)
            data[fn]=val;total+=size
            h=hashlib.sha1(val).hexdigest();crc=f'{zlib.crc32(val):08x}'
            if h!=r.get('sha1') or crc!=r.get('crc'): changed.append(fn)
            r.set('sha1',h);r.set('crc',crc)
        require(total==len(block),'template does not account for all existing bytes: '+name)
        flags={'load16_byte'} if name=='sprites' else {'load16_word_swap'} if name=='maincpu' else {None}
        require(linear(area,data,flags,interleaved=name=='sprites')==block,'region round-trip mismatch: '+name)
    require(len(data)==24 and sum(map(len,data.values()))==len(raw)-4096,'incomplete chip layout')
    require(not output.exists(),'output directory must be new')
    output.mkdir(parents=True)
    zet=output/'whpdm.zip';xe=output/'neogeo.xml'
    with zipfile.ZipFile(zet,'x') as z:
        for name,block in data.items():z.writestr(zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0)),block,compress_type=zipfile.ZIP_DEFLATED)
    ET.indent(root);xe.write_text('<?xml version="1.0"?>\n<!DOCTYPE softwarelist SYSTEM "softwarelist.dtd">\n'+ET.tostring(root,encoding='unicode')+'\n',encoding='utf-8')
    _,a,d=read_set(zet,xe)
    for name,area in a.items():
        flags={'load16_byte'} if name=='sprites' else {'load16_word_swap'} if name=='maincpu' else {None}
        require(linear(area,d,flags,interleaved=name=='sprites')==regions[name],'written archive round-trip mismatch: '+name)
    info={'source_neo_sha256':source_hash,'source_neo_bytes':len(raw),'template_sha256':sha(xml),'changed_template_chips':changed,
          'zip_sha256':sha(zet.read_bytes()),'xml_sha256':sha(xe.read_bytes()),'chip_count':len(data),
          'scope':'lossless existing NEO payload mapping; no standard-layout equivalence when chip hashes differ'}
    (output/'source.json').write_text(json.dumps(info,indent=2,sort_keys=True)+'\n')
    return info


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--neo',type=Path,required=True);p.add_argument('--template',type=Path,required=True)
    p.add_argument('--expected-neo-sha256',required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    try: print(json.dumps(convert(a.neo,a.template,a.expected_neo_sha256,a.out),indent=2))
    except (OSError,ValueError,KeyError,ET.ParseError,zipfile.BadZipFile) as exc: p.exit(1,str(exc)+'\n')


if __name__=='__main__':main()

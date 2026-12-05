#!/usr/bin/env python3
"""Normalize a verified WHP R MAME build and export a TerraOnion NEO image.
No ROM data included. Inputs must be the owner's compiled whpdm.zip and its XML.
"""
import argparse
import hashlib
import re
import struct
import xml.etree.ElementTree as ET
import zipfile
import zlib
from pathlib import Path

MIB = 1 << 20

def require(ok, message):
    if not ok:
        raise ValueError(message)

def hashes(data):
    return {'crc': f'{zlib.crc32(data):08x}', 'sha1': hashlib.sha1(data).hexdigest()}

def read_set(rom, xml):
    root = ET.parse(xml).getroot()
    sw = root.find("software[@name='whpdm']")
    require(sw is not None and len(root.findall('software')) == 1, 'Expected a dedicated whpdm software list')
    areas = {a.get('name'): a for a in sw.findall('part/dataarea')}
    require(set(areas) == {'maincpu', 'fixed', 'audiocpu', 'ymsnd:adpcma', 'sprites'}, 'Unexpected regions')
    data = {}
    with zipfile.ZipFile(rom) as z:
        names = z.namelist()
        require(len(names) == len(set(names)), 'Duplicate ZIP member')
        for area in areas.values():
            for r in area.findall('rom'):
                n = r.get('name')
                if n is None:
                    continue
                require(n not in data, 'Duplicate XML member: ' + n)
                b = z.read(n)
                require(hashes(b) == {k: r.get(k) for k in ('crc', 'sha1')}, 'Hash mismatch: ' + n)
                data[n] = b
        require(set(names) == set(data) and z.testzip() is None, 'ZIP/XML mismatch')
    return root, areas, data

def linear(area, data, flags, *, interleaved=False):
    size = int(area.get('size'), 0)
    require(0 < size <= 64*MIB, 'Invalid region size')
    out = bytearray(size)
    used = bytearray(size)
    previous = None
    pos = 0
    for r in area.findall('rom'):
        n = r.get('name'); flag = r.get('loadflag'); o = int(r.get('offset'), 0); length = int(r.get('size'), 0)
        if flag == 'continue':
            require(previous is not None and n is None and not interleaved, 'Unsupported continue')
            b = data[previous][pos:pos+length]; pos += length
        else:
            require(flag in flags and n in data, 'Unsupported load flag: ' + str(flag))
            if previous is not None:
                require(pos == len(data[previous]), 'Previous ROM not completely loaded')
            previous = n; pos = length; b = data[n][:length]
        step = 2 if interleaved else 1
        end = o + step*(length-1) + 1
        require(length > 0 and len(b) == length and o >= 0 and end <= size, 'ROM outside region')
        require(not any(used[o:end:step]), 'Overlapping ROM region')
        out[o:end:step] = b; used[o:end:step] = b'\1'*length
    require(previous is not None and pos == len(data[previous]), 'ROM not completely loaded')
    return bytes(out)

def normalize(rom, xml, out, reference=None):
    root, areas, data = read_set(rom, xml)
    cart = root.find("./software[@name='whpdm']/part")
    slots = cart.findall("feature[@name='slot']")
    require(not slots or (len(slots) == 1 and slots[0].get('value') == 'rom'),
            'WHP R requires the standard Neo Geo cartridge slot (rom)')
    if not slots:
        cart.insert(0, ET.Element('feature', name='slot', value='rom'))
    # Program bytes remain in chip order; MAME performs the word swap at load time.
    p = linear(areas['maincpu'], data, {'load16_word_swap'})
    s = linear(areas['fixed'], data, {None})
    m = linear(areas['audiocpu'], data, {None})
    v = linear(areas['ymsnd:adpcma'], data, {None})
    c = linear(areas['sprites'], data, {'load16_byte'}, interleaved=True)
    require(len(p) in (8*MIB,9*MIB) and len(s) in (0x20000,0x40000) and not any(s[0x20000:]) and len(m)==0x40000 and len(v)==8*MIB and len(c) in (44*MIB,64*MIB), 'Unexpected WHP R region sizes')
    s=s[:0x20000]; c64=c.ljust(64*MIB,b'\0'); new={}
    def replace(key,size,parts,flag=None):
        area=areas[key]
        for r in list(area): area.remove(r)
        area.set('size',hex(size))
        for name,offset,b in parts:
            new[name]=b
            attrs=dict(name=name,offset=hex(offset),size=hex(len(b)),**hashes(b))
            if flag: attrs['loadflag']=flag
            ET.SubElement(area,'rom',attrs)
    replace('maincpu',len(p),[('whpr-p1.p1',0,p[:2*MIB]),('whpr-p2.p2',2*MIB,p[2*MIB:])],'load16_word_swap')
    replace('fixed',len(s),[('whpr-s1.s1',0,s)])
    replace('audiocpu',len(m),[('whpr-m1.m1',0,m)])
    replace('ymsnd:adpcma',len(v),[(f'whpr-v{i+1}.v{i+1}',i*2*MIB,v[i*2*MIB:(i+1)*2*MIB]) for i in range(4)])
    replace('sprites',len(c64),[(f'whpr-c{2*i+j+1}.c{2*i+j+1}',i*8*MIB+j,c64[i*8*MIB+j:(i+1)*8*MIB:2]) for i in range(8) for j in range(2)],'load16_byte')
    # Validate all regions, not just sprites, before publishing.
    require(linear(areas['maincpu'],new,{'load16_word_swap'})==p,'P round trip')
    for key,expected in [('fixed',s),('audiocpu',m),('ymsnd:adpcma',v)]:
        require(linear(areas[key],new,{None})==expected,key+' round trip')
    require(linear(areas['sprites'],new,{'load16_byte'},interleaved=True)==c64,'C round trip')
    header=bytearray(4096); header[:4]=b'NEO\x01'
    struct.pack_into('<10I',header,4,len(p),len(s),len(m),len(v),0,len(c64),1995,2,0,0x90)
    header[44:44+len(b'World Heroes Perfect Deathmatch')]=b'World Heroes Perfect Deathmatch'
    header[77:77+len(b'ADK / SNK')]=b'ADK / SNK'
    if reference:
        with zipfile.ZipFile(reference) as z:
            names=[n for n in z.namelist() if n.lower().endswith('.neo')]
            require(len(names)==1,'Expected one reference NEO')
            ref=z.read(names[0])
        require(ref[:4]==b'NEO\x01' and struct.unpack_from('<6I',ref,4)==(len(p),len(s),len(m),len(v),0,len(c)) and ref[4096:]==p+s+m+v+c,'Reference NEO payload mismatch')
        header=bytearray(ref[:4096]);struct.pack_into('<I',header,24,len(c64))
    neo=bytes(header)+p+s+m+v+c64
    ET.indent(root); text='<?xml version="1.0"?>\n<!DOCTYPE softwarelist SYSTEM "softwarelist.dtd">\n'+ET.tostring(root,encoding='unicode')+'\n'
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    names=('whpdm.zip','neogeo.xml','WHPR.neo')
    require(not any((out/n).exists() for n in names),'Refusing to overwrite output')
    with zipfile.ZipFile(out/'whpdm.zip','x',zipfile.ZIP_DEFLATED) as z:
        for n,b in new.items():z.writestr(n,b)
    (out/'neogeo.xml').write_text(text,encoding='utf-8')
    with (out/'WHPR.neo').open('xb') as f:f.write(neo)
    read_set(out/'whpdm.zip',out/'neogeo.xml')
    print('PASS: 24 verified components; NEO SHA256',hashlib.sha256(neo).hexdigest())

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('rom',type=Path);a.add_argument('xml',type=Path);a.add_argument('output',type=Path);a.add_argument('--reference',type=Path)
    args=a.parse_args();normalize(args.rom,args.xml,args.output,args.reference)

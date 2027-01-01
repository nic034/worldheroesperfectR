#!/usr/bin/env python3
"""WHPR stock-ROM patcher. Python 3.9+, standard library / Tkinter."""
import argparse
import hashlib
import io
import json
import os
import queue
import struct
import tempfile
import threading
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED
from zlib import crc32

ROOT = Path(__file__).resolve().parent
PACK = ROOT / 'WHPR_IPS.zip'
OUT = ROOT / 'OUT'
P1_UPDATE_NAME = 'WHPR_IPS.ips'
LIMIT = 1 << 24
M = 1 << 20
NAMES = ('whpdm.zip', 'neogeo.xml', 'WHPR.neo')
NEOSD_NAME = 'WHPR_NeoSD_C32.neo'
NEOSD_PATCH = 'neosd_c32.ips'
BACKBIT_NAME = 'WHPR_BackBit.zip'
DARKSOFT_NAME = 'WHPR_Darksoft.zip'
BACKBIT_PROM_LIMIT = 8 * M
BACKBIT_PAGE = 0x20000
MAME_XML_HEADER = b'<?xml version="1.0"?>\n<!DOCTYPE softwarelist SYSTEM "softwarelist.dtd">\n'
WHP_VERSIONED_C_ROMS = frozenset({
    '090-c1.c1', '090-c2.c2', '064-c3.c3', '064-c4.c4', '064-c5.c5', '064-c6.c6',
})


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(data):
    return len(data), f'{crc32(data):08x}', hashlib.sha1(data).hexdigest()


def apply_ips(source, patch):
    require(len(source) <= LIMIT and patch.startswith(b'PATCH'), 'Invalid IPS header/source')
    out = bytearray(source); pos = 5
    while True:
        require(pos + 3 <= len(patch), 'Missing IPS EOF')
        field = patch[pos:pos+3]; pos += 3
        if field == b'EOF':
            tail = patch[pos:]
            require(len(tail) in (0, 3), 'Invalid IPS EOF trailer')
            if tail:
                size = int.from_bytes(tail, 'big')
                out = out[:size] + bytes(max(0, size-len(out)))
            return bytes(out)
        offset = int.from_bytes(field, 'big')
        require(pos+2 <= len(patch), 'Truncated IPS record')
        size = int.from_bytes(patch[pos:pos+2], 'big'); pos += 2
        if size:
            require(pos+size <= len(patch), 'Truncated IPS literal')
            data = patch[pos:pos+size]; pos += size
        else:
            require(pos+3 <= len(patch), 'Truncated IPS RLE')
            size = int.from_bytes(patch[pos:pos+2], 'big')
            require(size > 0, 'Empty IPS RLE')
            data = patch[pos+2:pos+3]*size; pos += 3
        end = offset+size
        require(end <= LIMIT, 'IPS record exceeds 16 MiB')
        if end > len(out): out.extend(bytes(end-len(out)))
        out[offset:end] = data


def unique(z):
    names = z.namelist()
    require(len(names) == len(set(names)), 'Duplicate ZIP entry')
    return set(names)


def wanted(e):
    size = e['cible_taille']
    require(type(size) is int and 0 < size <= LIMIT, 'Invalid target size')
    return size, e['cible_crc32'], e['cible_sha1']


def verify_patch(bundle, e, data):
    if e['ips'] is not None:
        raw = bundle.read(e['ips'])
        require(len(raw) == e['ips_taille'], 'IPS size mismatch: '+e['ips'])
        data = apply_ips(data, raw)
    require(identity(data) == wanted(e), 'Size/CRC32/SHA-1 mismatch: '+e['cible'])
    return data


def stock_stage(src, base, report=print):
    unique(src); unique(base)
    entries = json.loads(base.read('manifeste.json'))
    require(len(entries) == 24 and len({e['cible'] for e in entries}) == 24, 'Invalid stock-stage manifest')
    by_crc = {}
    for info in src.infolist():
        if not info.is_dir() and info.file_size <= LIMIT:
            by_crc.setdefault(f'{info.CRC:08x}', []).append(info)

    version = 'A'
    versioned = {e['cible']: e for e in entries if e['cible'] in WHP_VERSIONED_C_ROMS}
    if versioned.keys() == WHP_VERSIONED_C_ROMS:
        legacy = all(e.get('source_crc32', e['cible_crc32']) in by_crc for e in versioned.values())
        if not legacy:
            require(all(e['cible_crc32'] in by_crc for e in versioned.values()),
                    'Incomplete or unsupported WHP C-ROM set. Use a complete version A (legacy) or version B (MAME) ZIP.')
            version = 'B'

    result = {}
    for i, e in enumerate(entries, 1):
        name = e['cible']
        normalized = version == 'B' and name in versioned
        if e['source'] == '(fichier vide)':
            data = b''
        else:
            crc = e['cible_crc32'] if normalized else e.get('source_crc32', e['cible_crc32'])
            candidates = by_crc.get(crc, [])
            require(len(candidates) == 1,
                    f'WHP version {version}: expected one source CRC {crc} for {name}; found {len(candidates)}')
            data = src.read(candidates[0])
        # Version B already contains the six normalized MAME sprite ROMs.
        if normalized:
            require(identity(data) == wanted(e), 'Size/CRC32/SHA-1 mismatch: ' + name)
        else:
            data = verify_patch(base, e, data)
        result[name] = data
        report(f'[{i:02d}/48] Base: {name} verified')
    report(f'WHP source version {version} verified.')
    return result


def layout(xml):
    root = ET.fromstring(xml)
    software = root.findall('software')
    require(root.tag == 'softwarelist' and root.get('name') == 'neogeo' and len(software) == 1 and software[0].get('name') == 'whpdm', 'Invalid MAME software list')
    parts = software[0].findall('part')
    require(len(parts)==1 and parts[0].get('interface')=='neo_cart', 'Invalid cart part')
    slots = parts[0].findall("feature[@name='slot']")
    require(not slots or (len(slots) == 1 and slots[0].get('value') == 'rom'),
            'WHP R requires the standard Neo Geo cartridge slot (rom)')
    areas = parts[0].findall('dataarea')
    require(len(areas)==5,'Unexpected XML regions')
    program_size = int(areas[0].get('size'),0)
    require(program_size in (8*M,9*M),'Unexpected program ROM size')
    specs = [('maincpu',program_size,[(2*M,0,'load16_word_swap'),(program_size-2*M,2*M,'load16_word_swap')]),('fixed',0x20000,[(0x20000,0,None)]),('audiocpu',0x40000,[(0x40000,0,None)]),('ymsnd:adpcma',8*M,[(2*M,i*2*M,None) for i in range(4)]),('sprites',64*M,[(4*M,(i//2)*8*M+i%2,'load16_byte') for i in range(16)])]
    expected = {}; ordered = []
    for area,(region,size,records) in zip(areas,specs):
        require(area.get('name')==region and int(area.get('size'),0)==size,'Invalid XML region '+region)
        roms=area.findall('rom'); require(len(roms)==len(records) and len(area)==len(roms),'Invalid XML ROM count')
        names=[]
        for node,(length,offset,flag) in zip(roms,records):
            n=node.get('name','')
            require(n.startswith('whpr-') and Path(n).name==n and '/' not in n and '\\' not in n and n not in expected,'Invalid XML filename')
            require(int(node.get('size'),0)==length and int(node.get('offset'),0)==offset and node.get('loadflag')==flag,'Invalid XML layout: '+n)
            expected[n]=(length,node.get('crc'),node.get('sha1')); names.append(n)
        ordered.append(names)
    return expected,ordered


def source_from_parts(intermediate, parts, target_size):
    pieces = []
    total = 0
    for part, offset, length in parts:
        require(type(offset) is int and type(length) is int and offset >= 0 and length >= 0
                and total + length <= target_size, 'Invalid source slice')
        if part is None:
            require(offset == 0, 'Invalid zero-fill offset')
            piece = bytes(length)
        else:
            raw = intermediate[part]
            require(offset + length <= len(raw), 'Source slice out of range')
            piece = raw[offset:offset+length]
        pieces.append(piece)
        total += length
    return b''.join(pieces)


def final_stage(intermediate, final, report=print):
    unique(final)
    xml=final.read('neogeo.xml'); expected,ordered=layout(xml)
    entries=json.loads(final.read('manifeste.json'))
    require(len(entries)==24 and len({e['cible'] for e in entries})==24 and {e['cible'] for e in entries}==set(expected),'Final manifest/XML mismatch')
    result={}
    for i,e in enumerate(entries,25):
        name=e['cible']; require(wanted(e)==expected[name],'Manifest/XML mismatch: '+name)
        source=source_from_parts(intermediate,e['source_parts'],expected[name][0])
        result[name]=verify_patch(final,e,source)
        report(f'[{i:02d}/48] WHPR: {name} verified')
    return result,xml,ordered


def make_neo(path, result, ordered, expected_hash):
    program_size = sum(len(result[n]) for n in ordered[0])
    header=bytearray(4096);header[:4]=b'NEO\x01'
    struct.pack_into('<10I',header,4,program_size,0x20000,0x40000,8*M,0,64*M,1995,2,0,0x90)
    name=b'World Heroes Perfect Deathmatch'; manufacturer=b'ADK / SNK'
    header[44:44+len(name)]=name;header[77:77+len(manufacturer)]=manufacturer
    digest=hashlib.sha256()
    with path.open('xb') as f:
        def write(b):
            f.write(b);digest.update(b)
        write(header)
        for names in ordered[:4]:
            for n in names:write(result[n])
        cs=ordered[4]
        for i in range(0,16,2):
            pair=bytearray(8*M);pair[::2]=result[cs[i]];pair[1::2]=result[cs[i+1]];write(pair)
    neo_hash = digest.hexdigest()
    require(path.stat().st_size == 4096 + program_size + 0x20000 + 0x40000 + 72*M, 'NEO size mismatch')
    if expected_hash is not None:
        require(neo_hash == expected_hash, 'NEO SHA-256 mismatch')
    return neo_hash


def make_neosd_c32(path, result, ordered, bundle, metadata):
    c32 = metadata.get('neosd_c32')
    require(isinstance(c32, dict) and NEOSD_PATCH in bundle.namelist(),
            'This IPS kit does not contain the NeoSD C32 option.')
    p2 = ordered[0][1]
    source = result[p2]
    require(len(source) == 6*M and hashlib.sha256(source).hexdigest() == c32.get('p2_sha256'),
            'This program does not match the NeoSD C32 overlay.')
    overlay = bundle.read(NEOSD_PATCH)
    require(hashlib.sha256(overlay).hexdigest() == c32.get('ips_sha256'), 'NeoSD C32 overlay checksum mismatch.')
    patched = dict(result)
    patched[p2] = apply_ips(source, overlay)
    require(len(patched[p2]) == len(source), 'NeoSD C32 changed the program size.')
    # One C pair contains 65,536 tiles. Each chip in the pair stores half of
    # each 128-byte tile. The verified relocation stays within those pairs.
    chips = ordered[4]
    for first, last, target in ((0x40000, 0x48000, 0x28000), (0x48000, 0x50000, 0x38000),
                                (0x50400, 0x58000, 0x18400)):
        length = (last-first)*64
        src_offset, dst_offset = (first & 0xFFFF)*64, (target & 0xFFFF)*64
        for lane in (0, 1):
            src = result[chips[2*(first >> 16) + lane]]
            dst_name = chips[2*(target >> 16) + lane]
            dst = result[dst_name]
            require(not any(dst[dst_offset:dst_offset+length]), 'NeoSD C32 destination is occupied.')
            patched[dst_name] = dst[:dst_offset] + src[src_offset:src_offset+length] + dst[dst_offset+length:]
    expected = c32.get('neo_sha256')
    require(isinstance(expected, str) and len(expected) == 64, 'Missing NeoSD C32 NEO checksum.')
    if metadata.get('neo_sha256') == TITLE_FIX_NEO_SHA256:
        require(expected == TITLE_FIX_C32_SHA256, 'Incorrect NeoSD C32 hash for the title fix.')
    elif metadata.get('neo_sha256') == CONTINUE_NEO_SHA256:
        require(expected == CONTINUE_C32_SHA256, 'Incorrect NeoSD C32 hash for the Continue fix.')
    elif metadata.get('neo_sha256') == COMBAT_NEO_SHA256:
        require(expected == COMBAT_C32_SHA256, 'Incorrect NeoSD C32 hash for the combat timing update.')
    elif metadata.get('neo_sha256') == MODE_SELECT_NEO_SHA256:
        require(expected == MODE_SELECT_C32_SHA256, 'Incorrect NeoSD C32 hash for the MODE SELECT contrast fix.')
    elif metadata.get('neo_sha256') == MVS_RASTER_NEO_SHA256:
        require(expected == MVS_RASTER_C32_SHA256, 'Incorrect NeoSD C32 hash for the MVS floor raster fix.')
    elif metadata.get('neo_sha256') == BOSS_DAMAGE_NEO_SHA256:
        require(expected == BOSS_DAMAGE_C32_SHA256, 'Incorrect NeoSD C32 hash for the boss damage adjustment.')
    elif metadata.get('neo_sha256') == CENTER_ZEUS_NEO_SHA256:
        require(expected == CENTER_ZEUS_C32_SHA256, 'Incorrect NeoSD C32 hash for the centered Zeus slot.')
    elif metadata.get('neo_sha256') == DEATH_MATCH_HUD_NEO_SHA256:
        require(expected == DEATH_MATCH_HUD_C32_SHA256, 'Incorrect NeoSD C32 hash for the Death Match HUD and audio update.')
    elif metadata.get('neo_sha256') == JUNGLE_RASTER_NEO_SHA256:
        require(expected == JUNGLE_RASTER_C32_SHA256, 'Incorrect NeoSD C32 hash for the Jungle raster update.')
    elif metadata.get('neo_sha256') == TURBO_NEO_SHA256:
        require(expected == TURBO_C32_SHA256, 'Incorrect NeoSD C32 hash for the Standard and Turbo update.')
    elif metadata.get('neo_sha256') == JUNGLE_IRQ_NEO_SHA256:
        require(expected == JUNGLE_IRQ_C32_SHA256, 'Incorrect NeoSD C32 hash for the Jungle interrupt update.')
    elif metadata.get('neo_sha256') == SAW_RASTER_NEO_SHA256:
        require(expected == SAW_RASTER_C32_SHA256, 'Incorrect NeoSD C32 hash for the Saw arena raster update.')
    elif metadata.get('neo_sha256') == WATER_RASTER_NEO_SHA256:
        require(expected == WATER_RASTER_C32_SHA256, 'Incorrect NeoSD C32 hash for the Water arena raster update.')
    elif metadata.get('neo_sha256') == LATE_ARENA_RASTER_NEO_SHA256:
        require(expected == LATE_ARENA_RASTER_C32_SHA256, 'Incorrect NeoSD C32 hash for the late arena raster update.')
    elif metadata.get('neo_sha256') == JUMP_DIRECTION_NEO_SHA256:
        require(expected == JUMP_DIRECTION_C32_SHA256, 'Incorrect NeoSD C32 hash for the jump direction fix.')
    elif metadata.get('neo_sha256') == JUNGLE_FLOOR_NEO_SHA256:
        require(expected == JUNGLE_FLOOR_C32_SHA256, 'Incorrect NeoSD C32 hash for the Jungle floor update.')
    elif metadata.get('neo_sha256') == JUNGLE_FLOOR_V2_NEO_SHA256:
        require(expected == JUNGLE_FLOOR_V2_C32_SHA256, 'Incorrect NeoSD C32 hash for the Jungle floor update.')
    elif metadata.get('neo_sha256') == RESIDUAL_ARENA_NEO_SHA256:
        require(expected == RESIDUAL_ARENA_C32_SHA256, 'Incorrect NeoSD C32 hash for the residual arena correction.')
    elif metadata.get('neo_sha256') == OIL_GUARD_NEO_SHA256:
        require(expected == OIL_GUARD_C32_SHA256, 'Incorrect NeoSD C32 hash for the Death Match FIX correction.')
    elif metadata.get('neo_sha256') == COMBINED_NEO_SHA256:
        require(expected == COMBINED_C32_SHA256, 'Incorrect NeoSD C32 hash for the combined campaign correction.')
    elif metadata.get('neo_sha256') == GEOLITH_FIX_NEO_SHA256:
        require(expected == GEOLITH_FIX_C32_SHA256, 'Incorrect NeoSD C32 hash for the Geolith audio and navigation fix.')
    elif metadata.get('neo_sha256') == DM_PALETTE_NEO_SHA256:
        require(expected == DM_PALETTE_C32_SHA256, 'Incorrect NeoSD C32 hash for the Death Match palette guard.')
    elif metadata.get('neo_sha256') == QUOTE_MARGIN_NEO_SHA256:
        require(expected == QUOTE_MARGIN_C32_SHA256, 'Incorrect NeoSD C32 hash for the victory dialogue margin.')
    elif metadata.get('neo_sha256') == CPU_RECOVERY_NEO_SHA256:
        require(expected == CPU_RECOVERY_C32_SHA256, 'Incorrect NeoSD C32 hash for the bounded CPU recovery.')
    return make_neo(path, patched, ordered, expected)


def backbit_program_banks(program):
    """Pack the fixed window and selectors 0–7 in NeoDecode BANKS9 order."""
    require(len(program) == 9 * M, 'BackBit: expected the 9 MiB WHPR program layout')
    banks = []
    total = 0
    for index in range(9):
        start = index * M
        end = start + M
        # NeoDecode 1.0.9a keeps pd1 full and trims only uniform trailing
        # 128 KiB pages in switchable banks, down to one page per bank.
        if index:
            while total + end - start > start and end - start > BACKBIT_PAGE:
                page = program[end - BACKBIT_PAGE:end]
                if page.count(page[0]) != BACKBIT_PAGE:
                    break
                end -= BACKBIT_PAGE
        banks.append(program[start:end])
        total += end - start
    require(total <= BACKBIT_PROM_LIMIT,
            f'BackBit export unavailable: the nine program banks require {total:,} bytes '
            f'after NeoDecode packing. BackBit Platinum MVS supports {BACKBIT_PROM_LIMIT:,} bytes. '
            'The existing bank layout cannot be exported within that limit.')
    return banks


def make_backbit(path, result, ordered):
    program = b''.join(result[name] for name in ordered[0])
    if len(program) == BACKBIT_PROM_LIMIT:
        # Match NeoDecode's .neo import. The .neo interleaves each C pair;
        # the two BackBit lanes recover all odd and even chip numbers.
        entries = {
            'whpr.pd': program,
            'whpr.sd': result[ordered[1][0]],
            'whpr.md': result[ordered[2][0]],
            'whpr.va': b''.join(result[name] for name in ordered[3]),
            'whpr.cl': b''.join(result[name] for name in ordered[4][::2]),
            'whpr.ch': b''.join(result[name] for name in ordered[4][1::2]),
        }
    else:
        banks = backbit_program_banks(program)
        entries = {f'whpr.pd{index}': bank for index, bank in enumerate(banks, 1)}
        entries.update((name, result[name]) for names in ordered[1:] for name in names)
    write_verified_zip(path, entries, 'BackBit')


def make_darksoft(path, result, ordered):
    program = b''.join(result[name] for name in ordered[0])
    require(len(program) == 8 * M, 'Darksoft export requires the compact 8 MiB WHPR kit.')
    # Darksoft crom0 interleaves whole 16-bit words within each C pair.
    chips = ordered[4]
    sprites = bytearray(sum(len(result[name]) for name in chips))
    offset = 0
    for low_name, high_name in zip(chips[::2], chips[1::2]):
        low, high = result[low_name], result[high_name]
        require(len(low) == len(high) and len(low) % 2 == 0, 'Invalid Darksoft C-ROM pair')
        end = offset + len(low) + len(high)
        sprites[offset:end:4] = low[::2]
        sprites[offset + 1:end:4] = low[1::2]
        sprites[offset + 2:end:4] = high[::2]
        sprites[offset + 3:end:4] = high[1::2]
        offset = end
    entries = {
        'whpr/prom': program,
        'whpr/srom': result[ordered[1][0]],
        'whpr/m1rom': result[ordered[2][0]],
        'whpr/vroma0': b''.join(result[name] for name in ordered[3]),
        'whpr/crom0': sprites,
        # Standard P banking and full C-ROM addressing, including tile bit 18.
        'whpr/fpga': b'10',
    }
    write_verified_zip(path, entries, 'Darksoft')


def write_verified_zip(path, entries, label):
    with ZipFile(path, 'x', ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    with ZipFile(path) as archive:
        require(archive.namelist() == list(entries)
                and all(archive.read(name) == data for name, data in entries.items()),
                f'{label} ZIP round-trip failed')



# Release guard: the original published bundle omitted seven source-level fixes.
# Accept that exact bundle and apply the audited 31-byte P1 update.
# A rebuilt corrected bundle already contains the fixes and needs no overlay.
OLD_PACK_SHA256 = '373c9566272a2957ae13693fd3ea3290ff608e0c487354943dee01f1a72180ca'
OLD_P1 = (2097152, 'c238e2cf', 'f6fc2dd9e98cafe3759770242c53351464aa9eed')
RESTORED_P1 = (2097152, '1c179c73', '0c60aa6a477567903a8ee5aaac3483377d5791f5')
RESTORED_NEO_SHA256 = 'b13404f33d57010e0d5f7d99f53cfa37c36cc6ca87c6451ba76bd007968162d9'
TITLE_REVEAL_P1 = (2097152, '3888aaa5', 'fce61442522b445615accabea47cf1bd60b3426b')
TITLE_REVEAL_NEO_SHA256 = '82745505375928419d6ed211a8f50d26b07090869999b8add2f2656e9626eca5'
SCB1_V2_P2 = (7340032, '54ff9741', '659537af6a112ab390a0c2d91504e8e94c2de7c5')
SCB1_V2_NEO_SHA256 = '524e783a8bef748f0fb6909051fbc26241826bc01907503c0b7504228d99f4dd'
NEOSD_TEST_P1 = (2097152, '92888ad6', 'e038890f97b48f18925a6ea5ac9a9507b7f839de')
NEOSD_TEST_P2 = (7340032, 'e6c2d161', 'fdc1c0570e1079eaed2562d7aa21dcf1a220c956')
NEOSD_TEST_NEO_SHA256 = 'bf437eeb5ce898e7f6bf9f157eabb8c749b4be65f352a2bc7ba7b95a23e7ffb9'
ZEUS_SATURN_P2 = (7340032, 'fe528bbf', '9c2fdaecacafd35afba279e0369eee25e2b1653b')
ZEUS_SATURN_NEO_SHA256 = '58d334a3dd81bc7338c12a932d884976101185f967f69408e7b25340b27ffc6a'
COMPACT_P1 = (2097152, '4cd5620d', '4696c2c8d3286baa0ac5a949c4199e4f7dfbd218')
STAGE_BANKING_P1 = (2097152, 'f4463ef8', '38de2337ab71aa42b252844db062f59248c34a70')
COMPACT_P2 = (6291456, '2c1f80cc', '124b236d7488059a84bd7b6d04a88b0d8256fb40')
TITLE_FIX_P1 = (2097152, '453e9193', '12ffe428f07ba2219792616ac2d2b187fb8048d8')
TITLE_FIX_P2 = (6291456, '64f3416a', 'b2c87484d291e3efb0d5bc7300a9984047cde9d2')
TITLE_FIX_NEO_SHA256 = '09340176eeb546885c8c26e4fc8def4be74e5cc7b931bccd8bbca29e632529e2'
TITLE_FIX_C32_SHA256 = 'c462426ca0124835f5755ee35bcf4c2498ccfb394ec0ed8d1318c50dc1d190dc'
CONTINUE_P1 = (2097152, '7a0e4874', '78905447cb5de499d8d385c1039208c631051b86')
CONTINUE_P2 = (6291456, 'f07e6b8a', 'a3c9a70e438b7553f881e98cbffa66429c3b0389')
CONTINUE_NEO_SHA256 = '93e1d772a8ddf03d25a1cca3b925f0199113c44f7a7859823ae5644fed1ae060'
CONTINUE_C32_SHA256 = 'df2cc637e6c2efa7060f2984e654279be0d4e1ec440bdff07413af9e49533d0d'
COMBAT_P2 = (6291456, '5ac9668a', '698922d392894313cdfceaee40f8a602b6f2eb58')
COMBAT_NEO_SHA256 = 'b23cb48899a6366735cb3e9d5e71d8633eb46c5e0f912d675bee91ef95a7d039'
COMBAT_C32_SHA256 = '42973f8aeeda3902a8f3ff13eca9032636801e4eae5af11b79c6bd468edb1464'
MODE_SELECT_P2 = (6291456, '694ff5f8', 'e101d7fb76049b231a1cfbeda1250f72a6ba068a')
MODE_SELECT_NEO_SHA256 = 'f890874f2bea692c7185e16926b97d1f775d9441a12262e125bf5b46e1b7723a'
MODE_SELECT_C32_SHA256 = '3ffec05caec062b63476b08fb874f4f3d385358bd390f53fcbb72a7f9d222217'
MVS_RASTER_P1 = (2097152, 'e2f677fe', 'dc94befec2f6f42416f4c417e068f1bf045f77c8')
MVS_RASTER_NEO_SHA256 = '21ba299680a92de6f9e55faec4d3c578c5165be17a52cdd8218d5e084ce53246'
MVS_RASTER_C32_SHA256 = '05ae70d168977f4258dc6ba1c27e3de02e1b7a0e82ca54dc452f66e77a3fee45'
BOSS_DAMAGE_P1 = (2097152, 'f2a755df', 'bda283eba9fb3df7b01c5ea4b0e1a1af45a188ec')
BOSS_DAMAGE_P2 = (6291456, '5d3f1b25', '8678b9f357429a8af9a3d04955d2204e6efd4808')
BOSS_DAMAGE_NEO_SHA256 = 'ec32fdde63abcaf9fb097cd5a74f0a1cbe3dc3e591b41374fa3a9dc33fe549f5'
BOSS_DAMAGE_C32_SHA256 = '94a2be6a2dc155054f3beb04c7cb0640ba345110886ea6936ab66c7507cafd86'
CENTER_ZEUS_P1 = (2097152, '77872bbf', 'e5ca1803c8ec49b329589f499e929633facdf92c')
CENTER_ZEUS_NEO_SHA256 = 'dd4f73278e66c332467877132d50bc8226adc77263cd987ae604dcfaefd9a950'
CENTER_ZEUS_C32_SHA256 = 'cd40740019695ca8060b7f9d86c8c589f0ab86b8f2b733fdd5fed89795a95a42'
DEATH_MATCH_HUD_P2 = (6291456, '7cc0ee43', 'b927716a759e8920e9d2544374e287d9d438d5fd')
DEATH_MATCH_HUD_M1 = (262144, '381336d8', 'fa10f9d6c3b5400fc4e4ede8db9ff161f1bd09d2')
DEATH_MATCH_HUD_NEO_SHA256 = 'd47bfa1a0b5ce233442142ca95cbb9688404157b699982d2667476faee6a7472'
DEATH_MATCH_HUD_C32_SHA256 = '1104b1385d0c9e0928da85b678b9e88137b98269b6af6d219fadb3d6c6d7cf8b'
JUNGLE_RASTER_P1 = (2097152, '66c3b93d', '28d2c9ea8e36e477dfa82fc91dc67393d0c1a201')
JUNGLE_RASTER_P2 = (6291456, '1f6872e4', '78b84835878bf8d061bbb17f2770f163a414a989')
JUNGLE_RASTER_NEO_SHA256 = 'c3b6e16a26528bb17c29477dab3130519f0f4a317dc9e571dff74f3bc7b1a5f2'
JUNGLE_RASTER_C32_SHA256 = 'aaf81f01c0c61677666458e7e91759f3716c553631499edcd9eb54a71b700eb2'
TURBO_P1 = (2097152, 'c63afb12', 'b899413feb43c79a0b40aa4091b8e06a3928a0b1')
TURBO_NEO_SHA256 = 'ec84f7d68c96798707c12f3c0065de83671a4956b21ab4275de4271da4fe0fa3'
TURBO_C32_SHA256 = 'f3e6f0c2a22ad5f773222e8cc00f1f868edd3315d223ba2bca5cbe99ff579290'
JUNGLE_IRQ_P1 = (2097152, '31537869', '3330b718582335535d92e496c38fb959ec5433eb')
JUNGLE_IRQ_NEO_SHA256 = '7b7eaf01780fc0b37670a0e67239e766c84d967aa8db92e9aee23de776fcade8'
JUNGLE_IRQ_C32_SHA256 = '918ceb277d9ffdde34ab57bce21ea852272349788d9e27f5bfe1d22deb981fb8'
SAW_RASTER_P1 = (2097152, 'c1f681b9', 'b677f4b13dbbd7a592b0e412a876ab66a11ea6d1')
SAW_RASTER_P2 = (6291456, 'a9c69093', 'c34e562c98b92044273420d8c677a7eef7bc7763')
SAW_RASTER_NEO_SHA256 = '78a73bb5a0a8be6d35f673ccc08f5db8505c4fdc7e8813fe758a7081e80b3b53'
SAW_RASTER_C32_SHA256 = '073096f0e9e5f21cbfb0323123b2f659865ac9969125cbafd4e83cfd1bb67886'
WATER_RASTER_P2 = (6291456, 'e5bcb698', 'ad75244475ceff664139406763c832ec74cb6aa3')
WATER_RASTER_NEO_SHA256 = 'a77364a8b719c4df58cf595d39db23901c9449ab4eb77a00db450c07cf01eca0'
WATER_RASTER_C32_SHA256 = '23762f2a92587e7a0b79a63eded5738294aa70d4ff516a6d4be8f501a43e157c'
LATE_ARENA_RASTER_P2 = (6291456, '18e731bb', 'a4583f061b1d06f931f61af331657b8a6a5af195')
LATE_ARENA_RASTER_NEO_SHA256 = '9950fbbddeeb74856942dcbb5db11527b43d9e773089203eca484784d46c1228'
LATE_ARENA_RASTER_C32_SHA256 = '212291ce951ca016c7bb88e9730c29e58de0fdd4fb843a4d9dd4921a34b05c55'
JUMP_DIRECTION_P1 = (2097152, 'e3674e53', '7254d41c9351beabc21aaf56396b4f44b29f0cd3')
JUMP_DIRECTION_NEO_SHA256 = 'e821a3a2e11e8c0a06add88b40c96d6ee17b6b740d5a488c24cb9c97af11fd3b'
JUMP_DIRECTION_C32_SHA256 = '2de8c29279a4ae619043ea0f8e81c76f31d43675bad648ec96602bf7b94adcae'
JUNGLE_FLOOR_NEO_SHA256 = '244b919f52dcad32798caa5f710927333abc41ad82e5e9accf816f7cfcece57a'
JUNGLE_FLOOR_C32_SHA256 = '91ae55f9239075d48a9f0aeb1e8e42dab7b0552c277c41edc2bee9dad080fa32'
JUNGLE_FLOOR_P2 = (6291456, '21be55d5', '8fc806d41284e8946c2db49cbf360f114b48f6ab')
JUNGLE_FLOOR_V2_NEO_SHA256 = 'a9ac852efd5534d0cec9e7899f733a6dee330601efe40805c8de75df37cd13b5'
JUNGLE_FLOOR_V2_C32_SHA256 = '6773d5206f8040e6ac1de84def5f04f42d324e6d308cf8cbc621f4c187de6206'
JUNGLE_FLOOR_V2_P2 = (6291456, 'a6a0e6dc', '06eb49c1e40f11e28838fc30387ddc38ea1830ec')
RESIDUAL_ARENA_NEO_SHA256 = 'd80d537a9eb3c326414619314cd6dc35d8f1802be7a9fcce3fc5938a6a0cabf5'
RESIDUAL_ARENA_C32_SHA256 = '28de4c516a4de0260e0b60914fec1f10a07856c1ed7bcc4f3b45610817b88686'
RESIDUAL_ARENA_P2 = (6291456, '2328cbf5', 'f53c81e4767a41a41eaeac874718a13ed8f016a1')
OIL_GUARD_NEO_SHA256 = 'a05f1aa941e146b1c061d57e200b140a1487eb77bbaf10afb83c95389b665cbd'
OIL_GUARD_C32_SHA256 = '1ebfeae263fc701d60d066401c08078c543e984db7952ea416069156e457d20d'
OIL_GUARD_P2 = (6291456, 'a0a23a21', '6d4a61d23c5e6cbf96e8b9f2c03fca9815d2a4ff')
COMBINED_P1 = (2097152, 'cdd0076b', 'c883ff8a8e0a0e1b09b658ebcc1339e668376731')
COMBINED_P2 = (6291456, 'df972c94', 'd242ef038acb29d8e8612ccccdeb686529bf95e2')
COMBINED_NEO_SHA256 = 'de9036a08e08afab7b99675f50b4e779eb4414639a58315f0830e7d9e2832b3a'
COMBINED_C32_SHA256 = '46f9fbfbefee80ae6ca11b635b5a8a8b6d82d32d16f7f10a80f28764d260458e'
GEOLITH_FIX_P1 = (2097152, 'bd4080e3', '2346eda2a47244a02acc4ffe07d310564bc7a2ad')
GEOLITH_FIX_M1 = (262144, '13127a54', '37f674f59958b8cc93f673a4d28958ac3faada46')
GEOLITH_FIX_NEO_SHA256 = 'b7e97e1ff7183747e6770a31ffb29346f76850b87c5600f825cce6451f6716c3'
GEOLITH_FIX_C32_SHA256 = 'c85044f01811bc802bfb4343e487c09496764b226c0090c16a90d91cd8258b09'
DM_PALETTE_P1 = (2097152, 'aaf8adcf', '4b7ef98bc66f1cb06d1e885a437a10591691a628')
DM_PALETTE_NEO_SHA256 = '8358984488a2a5044a9dc93b3ed2a0b664d561be9f31812392395196cec5a035'
DM_PALETTE_C32_SHA256 = '62c7d95077034d8dcd32a630d3c97bb1c2d43549f0360e6e5b5760784ce23d0b'
QUOTE_MARGIN_P1 = (2097152, 'f0403fe9', '4917cfc9880dabc81c72e8aa3fc606c4c75397a8')
QUOTE_MARGIN_P2 = (6291456, '44796b15', '03419cd4d43477cd29410c7c775d2bccc9d01999')
QUOTE_MARGIN_NEO_SHA256 = '9d8481cb67549ca3c69f1538cee7ac951946b871cd06374be0c957b4c3edb246'
QUOTE_MARGIN_C32_SHA256 = '19548b9bc07b9da67bca11ecd3754cefdcdb517c72610e7943c938a8e06fa93f'
CPU_RECOVERY_P1 = (2097152, '97b460ba', '253e13821457b35aa369d0a729721b690f746f00')
CPU_RECOVERY_P2 = (6291456, 'e823f7a9', 'f3a6c4ea8743c1ce97fbd4d5e712e1350f539141')
CPU_RECOVERY_NEO_SHA256 = 'f00f9c1cf973ffdb5304abac2b4908763909a0b97201b15aa772c07dcf1a8490'
CPU_RECOVERY_C32_SHA256 = 'd9b06588724d0aed6d3e413506c8f61c11972648f4f6cf311eab4d42df6c317b'
# R18 promotes only the isolated bounded CPU recovery correction.
CURRENT_KIT_METADATA = {
    'format': 'whpr-stock-v1',
    'base_sha256': '073e06cef9055be58427e12468ebf06a8b6e27af064a5235316ada67148d1cf6',
    'final_sha256': 'c2e6a9dcb091042e5b21a9dc93fbbc467bb9fb8244e943c2e52ebcf5bcf02f39',
    'neo_sha256': CPU_RECOVERY_NEO_SHA256,
    'neosd_c32': {
        'ips_sha256': 'f599190830c254b501ceb35ec7c8f0b558a500b212edbb803ff69c34a1640e91',
        'p2_sha256': '9d7229f54a971b6b86ff739cf8d79f85898d64591e12ffe8ca08a4a8e6b9a88d',
        'neo_sha256': CPU_RECOVERY_C32_SHA256,
    },
}
CURRENT_KIT_LABEL = 'R18 isolated bounded CPU recovery'

COMPACT_RELEASES = {
    (COMPACT_P1, (6291456, '48fc34f7', 'ad6fef4f2b883e266844a44573edaaa097049f27')):
        '8709c0d43a9f5df62a9591806870e094355f989fb1b85948da18e0556e0beeb8',
    (COMPACT_P1, COMPACT_P2):
        '36dd8f6951c0624f9675b764256e33a295831492c3a8294f20637a46fc0ed2f2',
    (STAGE_BANKING_P1, COMPACT_P2):
        'ccdf8dc6a7bc97bcb2646d74c0e4e70a9d3b16ebff330becd7f8e30b0eaa4642',
    (TITLE_FIX_P1, TITLE_FIX_P2): TITLE_FIX_NEO_SHA256,
    (CONTINUE_P1, CONTINUE_P2): CONTINUE_NEO_SHA256,
    (CONTINUE_P1, COMBAT_P2): COMBAT_NEO_SHA256,
    (CONTINUE_P1, MODE_SELECT_P2): MODE_SELECT_NEO_SHA256,
    (MVS_RASTER_P1, MODE_SELECT_P2): MVS_RASTER_NEO_SHA256,
    (BOSS_DAMAGE_P1, BOSS_DAMAGE_P2): BOSS_DAMAGE_NEO_SHA256,
    (CENTER_ZEUS_P1, BOSS_DAMAGE_P2): CENTER_ZEUS_NEO_SHA256,
    (JUNGLE_RASTER_P1, JUNGLE_RASTER_P2): JUNGLE_RASTER_NEO_SHA256,
    (CENTER_ZEUS_P1, DEATH_MATCH_HUD_P2): DEATH_MATCH_HUD_NEO_SHA256,
    (TURBO_P1, JUNGLE_RASTER_P2): TURBO_NEO_SHA256,
    (JUNGLE_IRQ_P1, JUNGLE_RASTER_P2): JUNGLE_IRQ_NEO_SHA256,
    (SAW_RASTER_P1, SAW_RASTER_P2): SAW_RASTER_NEO_SHA256,
    (SAW_RASTER_P1, WATER_RASTER_P2): WATER_RASTER_NEO_SHA256,
    (SAW_RASTER_P1, LATE_ARENA_RASTER_P2): LATE_ARENA_RASTER_NEO_SHA256,
    (JUMP_DIRECTION_P1, LATE_ARENA_RASTER_P2): JUMP_DIRECTION_NEO_SHA256,
    (JUMP_DIRECTION_P1, JUNGLE_FLOOR_P2): JUNGLE_FLOOR_NEO_SHA256,
    (JUMP_DIRECTION_P1, JUNGLE_FLOOR_V2_P2): JUNGLE_FLOOR_V2_NEO_SHA256,
    (JUMP_DIRECTION_P1, RESIDUAL_ARENA_P2): RESIDUAL_ARENA_NEO_SHA256,
    (JUMP_DIRECTION_P1, OIL_GUARD_P2): OIL_GUARD_NEO_SHA256,
    (COMBINED_P1, COMBINED_P2): COMBINED_NEO_SHA256,
    (GEOLITH_FIX_P1, COMBINED_P2): GEOLITH_FIX_NEO_SHA256,
    (DM_PALETTE_P1, COMBINED_P2): DM_PALETTE_NEO_SHA256,
    (QUOTE_MARGIN_P1, QUOTE_MARGIN_P2): QUOTE_MARGIN_NEO_SHA256,
    (CPU_RECOVERY_P1, CPU_RECOVERY_P2): CPU_RECOVERY_NEO_SHA256,
}
RELEASE_P1_IPS = bytes.fromhex('5041544348010c000001b9010c0100014e010c02000104010c040001de010c050001d704d7de00013904d7df00011004d7e000011004d7e100010004d7e200018804d7e30001fd04d7e500010c04d7e600016304d7e700010004d7e800010404d7e900016304d7ea00013c04d7eb00011004d7ec00016304d7ed00010004d7ee00017504d7ef00014e07945200010c07948200010c0794b200010c0794e400010c0829160001090a93be0001040af8e100010c0c4d0e0001050d5e5c00011a454f46')


def enforce_release(pack, result, xml, metadata, report):
    p1 = result['whpr-p1.p1']
    legacy = identity(p1) == OLD_P1
    if legacy:
        require(hashlib.sha256(pack.read_bytes()).hexdigest() == OLD_PACK_SHA256,
                'Obsolete or unknown IPS bundle; download the matching WHPR release')
        update = pack.with_name(P1_UPDATE_NAME)
        try:
            with update.open('rb') as f:
                patch = f.read(len(RELEASE_P1_IPS) + 1)
        except FileNotFoundError:
            patch = RELEASE_P1_IPS
            patch_source = f'embedded {P1_UPDATE_NAME}'
        else:
            require(patch == RELEASE_P1_IPS,
                    f'{P1_UPDATE_NAME} does not match this release. Restore or remove it to continue.')
            patch_source = P1_UPDATE_NAME
        result['whpr-p1.p1'] = apply_ips(p1, patch)
        xml = xml.replace(OLD_P1[1].encode(), RESTORED_P1[1].encode()).replace(OLD_P1[2].encode(), RESTORED_P1[2].encode())
        require(identity(result['whpr-p1.p1']) == RESTORED_P1, 'Release P1 verification failed')
        report(f'Release update: seven P1 corrections restored (31 bytes, {patch_source}).')
    final_p1 = identity(result['whpr-p1.p1'])
    compact_revisions = {
        COMPACT_P1: 'Compact banking',
        STAGE_BANKING_P1: 'Compact banking with IRQ-safe stage loading',
        TITLE_FIX_P1: 'Title-screen VRAM timing and restored logo flare',
        CONTINUE_P1: 'Death Match Continue fix',
        MVS_RASTER_P1: 'MVS Death Match floor raster fix',
        BOSS_DAMAGE_P1: 'Zeus and NEO-DIO damage adjustment',
        JUNGLE_RASTER_P1: 'Jungle Death Match cadence and raster update',
        CENTER_ZEUS_P1: 'Centered Zeus slot',
        TURBO_P1: 'Standard and Turbo speed selection',
        JUNGLE_IRQ_P1: 'Jungle interrupt timing and Standard/Turbo selection',
        SAW_RASTER_P1: 'Saw arena floor and foreground timing',
        JUMP_DIRECTION_P1: 'Restored directional input timing',
        COMBINED_P1: 'Synchronous ending bank handoff and Death Match camera reset',
        GEOLITH_FIX_P1: 'Geolith audio reset, MVS card saves and Zeus navigation',
        DM_PALETTE_P1: 'Death Match native palette animation guard',
        QUOTE_MARGIN_P1: 'Victory dialogue margin and palette guard',
        CPU_RECOVERY_P1: 'Bounded Death Match CPU recovery',
    }
    if final_p1 in compact_revisions:
        p2 = identity(result['whpr-p2.p2'])
        neo_hash = COMPACT_RELEASES.get((final_p1, p2))
        require(neo_hash is not None, 'Compact P2 verification failed')
        if neo_hash in (GEOLITH_FIX_NEO_SHA256, DM_PALETTE_NEO_SHA256, QUOTE_MARGIN_NEO_SHA256, CPU_RECOVERY_NEO_SHA256):
            require(identity(result['whpr-m1.m1']) == GEOLITH_FIX_M1, 'Geolith warm-reset M1 verification failed')
        elif neo_hash in (DEATH_MATCH_HUD_NEO_SHA256, JUNGLE_RASTER_NEO_SHA256,
                        TURBO_NEO_SHA256, JUNGLE_IRQ_NEO_SHA256, SAW_RASTER_NEO_SHA256, WATER_RASTER_NEO_SHA256, LATE_ARENA_RASTER_NEO_SHA256, JUMP_DIRECTION_NEO_SHA256, JUNGLE_FLOOR_NEO_SHA256, JUNGLE_FLOOR_V2_NEO_SHA256, RESIDUAL_ARENA_NEO_SHA256, OIL_GUARD_NEO_SHA256, COMBINED_NEO_SHA256):
            require(identity(result['whpr-m1.m1']) == DEATH_MATCH_HUD_M1, 'Death Match M1 verification failed')
        revision = {
            (JUMP_DIRECTION_P1, RESIDUAL_ARENA_P2): 'Arena-specific raster floor recovery for Exploding Spike and the two selector-5 arenas',
            (JUMP_DIRECTION_P1, OIL_GUARD_P2): 'Death Match FIX palette and Oil life-bar correction',
            (COMBINED_P1, COMBINED_P2): 'Synchronous ending bank handoff and Death Match camera reset',
            (JUMP_DIRECTION_P1, JUNGLE_FLOOR_V2_P2): 'Jungle stage-specific BE1C/BE1E floor IRQ classification and restored directional input',
            (JUMP_DIRECTION_P1, JUNGLE_FLOOR_P2): 'Jungle stage-specific floor installation and restored directional input',
            (SAW_RASTER_P1, WATER_RASTER_P2): 'Water arena floor and foreground timing',
            (SAW_RASTER_P1, LATE_ARENA_RASTER_P2): 'Floor raster timing for arenas 19, 1A and 1B',
            (CONTINUE_P1, COMBAT_P2): 'Death Match cadence update',
            (CONTINUE_P1, MODE_SELECT_P2): 'MODE SELECT text contrast fix',
            (CENTER_ZEUS_P1, DEATH_MATCH_HUD_P2): 'Death Match intro timer and Satellite Beam audio fixes',
        }.get((final_p1, p2), compact_revisions[final_p1])
    elif identity(result['whpr-p1.p1']) == NEOSD_TEST_P1:
        p2 = identity(result['whpr-p2.p2'])
        if p2 == ZEUS_SATURN_P2:
            revision, neo_hash = 'Zeus Saturn + MODE SELECT audio', ZEUS_SATURN_NEO_SHA256
        else:
            require(p2 == NEOSD_TEST_P2, 'NeoSD test P2 verification failed')
            revision, neo_hash = 'NeoSD playtest build', NEOSD_TEST_NEO_SHA256
    elif identity(result['whpr-p1.p1']) == TITLE_REVEAL_P1:
        if identity(result['whpr-p2.p2']) == SCB1_V2_P2:
            revision, neo_hash = 'animated title reveal + SCB1 v2 raster', SCB1_V2_NEO_SHA256
        else:
            revision, neo_hash = 'animated title reveal', TITLE_REVEAL_NEO_SHA256
    else:
        require(identity(result['whpr-p1.p1']) == RESTORED_P1, 'Release P1 verification failed')
        revision, neo_hash = 'previous restored release', RESTORED_NEO_SHA256
    if not legacy:
        require(metadata['neo_sha256'] == neo_hash, 'Incorrect release NEO hash')
    expected, ordered = layout(xml)
    require(set(result) == set(expected) and all(identity(b) == expected[n] for n,b in result.items()),
            'Release XML/component mismatch')
    report(f'Release: {revision}.')
    return result, xml, ordered, neo_hash


def standard_mame_xml(xml):
    root = ET.fromstring(xml)
    cart = root.find("./software[@name='whpdm']/part")
    if cart.find("feature[@name='slot']") is not None:
        return xml
    cart.insert(0, ET.Element('feature', name='slot', value='rom'))
    ET.indent(root)
    return MAME_XML_HEADER + ET.tostring(root, encoding='utf-8') + b'\n'


def read_kit(bundle):
    """Read the existing two IPS stages and verify their declared digests."""
    names = unique(bundle)
    meta = json.loads(bundle.read('release.json'))
    require(isinstance(meta, dict) and meta.get('format') == 'whpr-stock-v1',
            'Wrong IPS pack: use the full WHP.zip release bundle')
    base_data, final_data = bundle.read('base.zip'), bundle.read('final.zip')
    require(hashlib.sha256(base_data).hexdigest() == meta.get('base_sha256') and
            hashlib.sha256(final_data).hexdigest() == meta.get('final_sha256'),
            'IPS bundle integrity failure')
    return names, meta, base_data, final_data


def verify_current_payload(bundle, names, meta, final_data):
    """Pin the current stable payload, independently of ZIP wrapper changes."""
    require(meta == CURRENT_KIT_METADATA,
            'Not the current published game payload; restore the matching WHPR kit')
    require(names == {'base.zip', 'final.zip', 'release.json', 'WHPR_Patcher.py',
                      'neogeo.xml', 'README.txt', NEOSD_PATCH}, 'Unexpected current kit entries')
    require(hashlib.sha256(bundle.read(NEOSD_PATCH)).hexdigest() ==
            CURRENT_KIT_METADATA['neosd_c32']['ips_sha256'], 'NeoSD C32 overlay checksum mismatch')
    with ZipFile(io.BytesIO(final_data)) as final:
        unique(final)
        require(bundle.read('neogeo.xml') == final.read('neogeo.xml'), 'IPS bundle XML mismatch')
        expected, groups = layout(final.read('neogeo.xml'))
        require(len(expected) == 24 and (expected[groups[0][0]], expected[groups[0][1]]) ==
                (CPU_RECOVERY_P1, CPU_RECOVERY_P2) and expected[groups[2][0]] == GEOLITH_FIX_M1,
                'Current kit component fingerprints mismatch')


def check_kit(pack=PACK, report=print):
    """ROM-free integrity check of this exact published game payload."""
    pack = Path(pack)
    with ZipFile(pack) as bundle:
        names, meta, _, final_data = read_kit(bundle)
        verify_current_payload(bundle, names, meta, final_data)
        require(bundle.read('WHPR_Patcher.py') == Path(__file__).read_bytes(),
                'Patcher/kit mismatch: extract WHPR_Patcher.py from WHPR_IPS.zip')
        require(bundle.testzip() is None, 'IPS bundle ZIP CRC failure')
    report(f'Kit: {CURRENT_KIT_LABEL}.')
    report(f'Standard NEO expected SHA-256: {CPU_RECOVERY_NEO_SHA256}')
    report(f'NeoSD C32 expected SHA-256: {CPU_RECOVERY_C32_SHA256}')
    report('PASS: published kit integrity verified; no ROM built, no gameplay or hardware test.')
    return meta


def patch_rom(source, pack=PACK, output=OUT, report=print, *, backbit=False, darksoft=False, neosd=False):
    source,pack,output=map(Path,(source,pack,output))
    exports = [(name, writer) for enabled, name, writer in (
        (backbit, BACKBIT_NAME, make_backbit), (darksoft, DARKSOFT_NAME, make_darksoft)
    ) if enabled]
    outputs = NAMES + tuple(name for name, _ in exports) + ((NEOSD_NAME,) if neosd else ())
    require(source.suffix.lower() == '.zip', 'Select a WHP ROM ZIP (version A or B).')
    require(source.is_file(), 'WHP ROM ZIP not found')
    require(pack.is_file(), 'WHPR_IPS.zip not found beside the script')
    if output.is_symlink():raise ValueError('OUT must not be a symbolic link')
    try:
        output.mkdir(parents=True,exist_ok=True)
        if any((output/n).exists() or (output/n).is_symlink() for n in outputs):raise FileExistsError('OUT already contains a release file; move it before patching.')
        with tempfile.TemporaryDirectory(prefix='.whpr-',dir=output) as tmp:
            temp=Path(tmp)
            with ZipFile(source) as src, ZipFile(pack) as bundle:
                bundle_names, meta, base_data, final_data = read_kit(bundle)
                if meta.get('neo_sha256') == CPU_RECOVERY_NEO_SHA256:
                    verify_current_payload(bundle, bundle_names, meta, final_data)
                    report(f'Kit: {CURRENT_KIT_LABEL}.')
                with ZipFile(io.BytesIO(base_data)) as base, ZipFile(io.BytesIO(final_data)) as final:
                    intermediate=stock_stage(src,base,report)
                    result,xml,ordered=final_stage(intermediate,final,report)
                if 'neogeo.xml' in bundle_names:
                    require(bundle.read('neogeo.xml') == xml,
                            'IPS bundle XML mismatch: use the intact WHPR_IPS.zip')
                result,xml,ordered,neo_hash=enforce_release(pack,result,xml,meta,report)
                for name, writer in exports:
                    writer(temp / name, result, ordered)
                with ZipFile(temp/'whpdm.zip','x',ZIP_DEFLATED) as z:
                    for n,b in result.items():z.writestr(n,b)
                with ZipFile(temp/'whpdm.zip') as z:
                    require(z.testzip() is None and all(z.read(n)==b for n,b in result.items()),'ZIP round-trip failed')
                (temp/'neogeo.xml').write_bytes(standard_mame_xml(xml))
                make_neo(temp/'WHPR.neo',result,ordered,neo_hash)
                if neosd:
                    c32_hash = make_neosd_c32(temp / NEOSD_NAME, result, ordered, bundle, meta)
                    report(f'NeoSD C32 verified (SHA-256 {c32_hash}).')
            created=[]
            try:
                for n in outputs:
                    target=output/n
                    with target.open('xb') as dst, (temp/n).open('rb') as f:
                        created.append(target)
                        while True:
                            block=f.read(M)
                            if not block:break
                            dst.write(block)
            except BaseException:
                for target in created:target.unlink(missing_ok=True)
                raise
    except PermissionError as exc:
        raise PermissionError('Cannot write OUT or read input. Move the script, IPS and WHP.zip to a writable user folder (e.g. Documents). Administrator rights are not normally needed; no automatic UAC elevation is performed.') from exc
    report(f'PASS: 24 final ROM components verified. Output: {", ".join(outputs)}.')
    report('Data verification only; gameplay and physical hardware qualification are separate.')
    return output


def has_neosd_overlay(pack):
    try:
        with ZipFile(pack) as bundle:
            return NEOSD_PATCH in bundle.namelist()
    except (OSError, BadZipFile):
        return False


def gui():
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    root=tk.Tk();root.title('WHPR | ROM Patcher — R16 tools');root.geometry('760x490');root.resizable(False,False)
    frame=ttk.Frame(root,padding=18);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='WORLD HEROES PERFECT R',font=('Segoe UI',19,'bold')).pack(anchor='w')
    ttk.Label(frame,text='WHP version A or B → MAME + NeoSD / Geolith / MiSTer').pack(anchor='w',pady=(0,12))
    row=ttk.Frame(frame);row.pack(fill='x');row.columnconfigure(1,weight=1)
    default_source = next((ROOT / name for name in ('WHP.zip', 'whp_v2.zip') if (ROOT / name).is_file()), '')
    source=tk.StringVar(value=str(default_source))
    ttk.Label(row,text='Original WHP ZIP').grid(row=0,column=0,padx=(0,8));ttk.Entry(row,textvariable=source).grid(row=0,column=1,sticky='ew')
    def browse():
        value=filedialog.askopenfilename(filetypes=[('ZIP archives','*.zip')]);
        if value:source.set(value)
    ttk.Button(row,text='Browse…',command=browse).grid(row=0,column=2,padx=(8,0))
    ttk.Label(frame,text='Output: '+str(OUT),wraplength=710).pack(anchor='w',pady=(10,0))
    ttk.Label(frame,text='IPS: '+str(PACK),wraplength=710).pack(anchor='w')
    backbit=tk.BooleanVar(value=False)
    ttk.Checkbutton(frame,text='Include BackBit Platinum MVS export (8 MiB PROM limit)',
                    variable=backbit).pack(anchor='w',pady=(4,0))
    darksoft=tk.BooleanVar(value=False)
    ttk.Checkbutton(frame,text='Include Darksoft Neo Geo Multi export',
                    variable=darksoft).pack(anchor='w')
    neosd=tk.BooleanVar(value=has_neosd_overlay(PACK))
    ttk.Checkbutton(frame,text='Include NeoSD C32 export (sprite tile compatibility)',
                    variable=neosd).pack(anchor='w')
    progress=ttk.Progressbar(frame,maximum=48);progress.pack(fill='x',pady=8)
    log=tk.Text(frame,height=9,state='disabled');log.pack(fill='both',expand=True)
    status=tk.StringVar(value='Ready' if PACK.is_file() else 'Missing WHPR_IPS.zip');ttk.Label(frame,textvariable=status,wraplength=710).pack(anchor='w')
    messages=queue.Queue();running=False
    def append(s):
        log.configure(state='normal');log.insert('end',s+'\n');log.see('end');log.configure(state='disabled')
    def start():
        nonlocal running
        if running:return
        path=source.get().strip()
        if not path:messagebox.showerror('Missing input','Select the original WHP ROM ZIP.');return
        include_backbit=backbit.get()
        include_darksoft=darksoft.get()
        include_neosd=neosd.get()
        running=True;button.configure(state='disabled');progress['value']=0;status.set('Patching and verifying…')
        def work():
            try:messages.put(('done',str(patch_rom(path,report=lambda s:messages.put(('log',s)),
                                                  backbit=include_backbit,darksoft=include_darksoft,neosd=include_neosd))))
            except Exception as exc:messages.put(('error',str(exc)))
        threading.Thread(target=work,daemon=True).start()
    def poll():
        nonlocal running
        while True:
            try:kind,value=messages.get_nowait()
            except queue.Empty:break
            append(value)
            if kind=='log' and value.startswith('['):progress['value']=int(value[1:3])
            elif kind in ('done','error'):
                running=False;button.configure(state='normal');status.set('PASS — data verified in OUT; hardware test separate.' if kind=='done' else 'FAILED — see log.')
                if kind=='error':messagebox.showerror('Patch failed',value)
        root.after(100,poll)
    def close():
        if running:messagebox.showinfo('Patching','Please allow verification to finish.')
        else:root.destroy()
    button=ttk.Button(frame,text='PATCH & VERIFY ROM',command=start);button.pack(anchor='e',pady=6)
    root.protocol('WM_DELETE_WINDOW',close);root.after(100,poll);root.mainloop()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    action=parser.add_mutually_exclusive_group()
    action.add_argument('--apply', metavar='WHP_ZIP', help='Original WHP version A or B ZIP.')
    action.add_argument('--check-kit',action='store_true',help='Verify the current published IPS kit without ROM input or output.')
    parser.add_argument('--backbit',action='store_true',help='Also export for BackBit Platinum MVS if the program fits.')
    parser.add_argument('--darksoft',action='store_true',help='Also export for Darksoft Neo Geo Multi from the compact kit.')
    parser.add_argument('--neosd',action='store_true',help='Also export the NeoSD C32 sprite compatibility build.')
    args=parser.parse_args()
    if args.check_kit:
        if args.backbit or args.darksoft or args.neosd:
            parser.error('Export options require --apply WHP_ZIP.')
        try:
            check_kit()
        except (OSError, ValueError, KeyError, BadZipFile) as exc:
            parser.exit(1,f'{exc}\n')
    elif args.apply:
        try:
            patch_rom(args.apply,backbit=args.backbit,darksoft=args.darksoft,neosd=args.neosd)
        except (OSError, ValueError) as exc:
            parser.exit(1,f'{exc}\n')
    elif args.backbit or args.darksoft or args.neosd:
        parser.error('Export options require --apply WHP_ZIP. The graphical interface has export checkboxes.')
    else:gui()

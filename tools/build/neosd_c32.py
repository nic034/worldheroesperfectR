#!/usr/bin/env python3
"""Build the NeoSD C32 program overlay from a verified compact WHPR image."""

import argparse
import hashlib
import json
import struct
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from mkips import ips_create

MIB = 1 << 20
HEADER = 4096
TILE_SIZE = 128
BLANK_TILE = 0x18240
CODE = 0x239E30
STAGES = (2, 3, 4, 4, 5, 6, 5, 2)
ASM = Path(__file__).resolve().parents[2] / 'src/asm/neosd_c32.s'
RELOCATIONS = ((0x40000, 0x48000, 0x28000), (0x48000, 0x50000, 0x38000),
               (0x50400, 0x58000, 0x18400))
SOURCES = {
    '36dd8f6951c0624f9675b764256e33a295831492c3a8294f20637a46fc0ed2f2',
    'ccdf8dc6a7bc97bcb2646d74c0e4e70a9d3b16ebff330becd7f8e30b0eaa4642',
    '09340176eeb546885c8c26e4fc8def4be74e5cc7b931bccd8bbca29e632529e2',
    '93e1d772a8ddf03d25a1cca3b925f0199113c44f7a7859823ae5644fed1ae060',
    'b23cb48899a6366735cb3e9d5e71d8633eb46c5e0f912d675bee91ef95a7d039',
    'f890874f2bea692c7185e16926b97d1f775d9441a12262e125bf5b46e1b7723a',
    '21ba299680a92de6f9e55faec4d3c578c5165be17a52cdd8218d5e084ce53246',
    'ec32fdde63abcaf9fb097cd5a74f0a1cbe3dc3e591b41374fa3a9dc33fe549f5',
    'dd4f73278e66c332467877132d50bc8226adc77263cd987ae604dcfaefd9a950',
    'a05f1aa941e146b1c061d57e200b140a1487eb77bbaf10afb83c95389b665cbd',
    'de9036a08e08afab7b99675f50b4e779eb4414639a58315f0830e7d9e2832b3a',
    'b7e97e1ff7183747e6770a31ffb29346f76850b87c5600f825cce6451f6716c3',
    '8358984488a2a5044a9dc93b3ed2a0b664d561be9f31812392395196cec5a035',
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def word(data, p):
    return struct.unpack_from('>H', data, p)[0]


def long(data, p):
    return struct.unpack_from('>I', data, p)[0]


def set_word(data, p, value):
    struct.pack_into('>H', data, p, value)


def swap(data):
    output = bytearray(len(data))
    output[::2], output[1::2] = data[1::2], data[::2]
    return output


def tile_pair(tile, attr):
    return ((attr & 0xF0) << 12) | tile


def attr_for(tile, attr):
    return (attr & 0xFF0F) | ((tile >> 12) & 0xF0)


def translate(tile):
    if tile < 0x40000:
        return tile
    for first, last, target in RELOCATIONS:
        if first <= tile < last:
            return target + tile - first
    check(tile < 0x60000, f'Unexpected C-ROM tile {tile:05x}')
    return BLANK_TILE + (tile & 7)


def patch_pair(data, p):
    old_attr = word(data, p + 2)
    tile = translate(tile_pair(word(data, p), old_attr))
    struct.pack_into('>HH', data, p, tile & 0xFFFF, attr_for(tile, old_attr))


def selector(bank, symbols, code):
    check(bank[0x3108C:0x31090] == bytes.fromhex('41fa5524'), 'Unexpected selector VRAM loader')
    p = 0x365B2
    pairs = 0
    while (address := word(bank, p)) != 0xFFFF:
        count = word(bank, p + 2) + 1
        p += 4
        if address < 0x7000:
            check(address % 64 == 0 and count == 64, 'Unexpected SCB1 selector block')
            for q in range(p, p + 2 * count, 4):
                patch_pair(bank, q)
                pairs += 1
        p += 2 * count
    check(pairs == 2944 and p + 2 == 0x39E1E, 'Unexpected selector snapshot size')
    # This bank reserves 0x231000–0x23FFFF for the selector context.
    check(p + 2 <= CODE - 0x200000 and CODE + len(code) <= 0x240000,
          'Selector remap exceeds reserved space')
    bank[CODE-0x200000:CODE-0x200000+len(code)] = code
    sites = {
        0x30000: ('c32_d6a2', '3486484600460040348648464e75'),
        0x3000E: ('c32_d7a2', '348748470047004034874e75'),
        0x3001A: ('c32_d1a0', '3081484100410040308148414e75'),
        0x30028: ('c32_d1a0n', '308148410041004030814e75'),
    }
    for offset, (symbol, signature) in sites.items():
        old = bytes.fromhex(signature)
        check(bank[offset:offset+len(old)] == old, f'Unexpected selector draw routine {symbol}')
        bank[offset:offset+6] = struct.pack('>HI', 0x4EF9, symbols[symbol])
    return pairs


def column(bank, p):
    """Translate each five-byte segment header and the explicit tile attributes."""
    rows = 0
    while rows < 64:
        count, kind = bank[p] & 0x3F, bank[p] & 0xC0
        old_tile, old_attr = word(bank, p + 3), bank[p + 2]
        new_tile = translate(tile_pair(old_tile, old_attr))
        set_word(bank, p + 3, new_tile & 0xFFFF)
        bank[p + 2] = attr_for(new_tile, old_attr)
        width = {0: 2, 0x40: 2, 0x80: 1, 0xC0: 3}[kind]
        if kind == 0 and old_attr & 0x0C == 0x0C:
            width = 0
        for i in range(count) if width else ():
            q = p + 5 + i * width
            extra_attr = bank[q + width - 2] if kind in (0, 0xC0) else old_attr
            extra_tile = (old_tile & 0xFF00) | bank[q + width - 1]
            moved = translate(tile_pair(extra_tile, extra_attr))
            check((moved ^ new_tile) & 0xFF00 == 0, 'Column tile escaped its shared offset page')
            bank[q + width - 1] = moved & 0xFF
            if kind in (0, 0xC0):
                bank[q + width - 2] = attr_for(moved, extra_attr)
            else:
                check((moved ^ new_tile) & 0xF0000 == 0, 'Column tile escaped its shared bank')
        rows += count + 1
        p += 5 + count * width
    check(rows == 64, 'Column length must be 64 tiles')
    return p


def stage_columns(bank, stage_struct):
    seqs = [long(bank, stage_struct + 4*i) - 0x200000 for i in range(5)]
    start, table = min(seqs), seqs[4]
    check(0xF7800 <= start <= table < len(bank), 'Unexpected column table')
    starts = set()
    p = table
    while p < min(starts, default=len(bank)):
        address = long(bank, p) - 0x200000
        if max(start, table) < address < len(bank):
            starts.add(address)
        p += 2
    check(starts and p - min(starts) <= 1, 'No contiguous stage columns')
    starts = sorted(starts)
    for i, p in enumerate(starts):
        end = column(bank, p)
        if i + 1 < len(starts):
            check(end == starts[i+1], 'Stage stream boundaries differ')
    return len(starts)


def panoramas(bank):
    # B2_OBJ takes pstruct via a PC-relative LEA. Its pointer to pairs
    # immediately follows the four zero fields, and the pairs follow SCB3.
    candidates = []
    sig = bytes(16)
    start = 0xF8800
    while (p := bank.find(sig, start, 0xFA000)) != -1:
        if long(bank, p + 16) == p + 0x200000 + 24 and bank[p+20:p+24] == b'\x00\x32\x00\x00':
            candidates.append(p)
        start = p + 1
    check(len(candidates) == 1, 'Expected one panorama structure per arena bank')
    table = candidates[0] + 24
    blocks = {(long(bank, table + i*4) - 0x200000, 0x780 if i % 2 == 0 else 0x640)
              for i in range(4)}
    for start, count in sorted(blocks):
        check(0xFB000 <= start <= len(bank) - count, 'Unexpected panorama block')
        for p in range(start, start + count, 4):
            patch_pair(bank, p)
    return len(blocks)


def relocate_frame(bank, p):
    width, height, kind = bank[p + 4:p + 7]
    attr, base, tilemap = struct.unpack_from('>HHI', bank, p + 8)
    tilemap -= 0x200000
    check(kind in (2, 3) and width < 32 and height < 32, 'Unexpected imported sprite frame')
    if not attr:
        return False
    check(tilemap >= p+16 and attr & 0x40, 'Unexpected imported frame attributes')
    if kind == 3:
        mask_size = 1 if height < 8 else 2 if height < 16 else 4
        count = sum(bin(value).count('1') for value in bank[tilemap:tilemap+(width+1)*mask_size])
        old = tile_pair(base, attr)
        new = translate(old)
        check(count > 0 and translate(old + count - 1) == new + count - 1
              and (new ^ (new + count - 1)) & 0xF0000 == 0, 'Sequential frame crosses a C32 range')
        struct.pack_into('>HH', bank, p+8, attr_for(new, attr), new & 0xFFFF)
        return True
    current, q = attr, tilemap
    tiles = []
    for _ in range(width+1):
        remaining = height + 1
        while remaining:
            first = bank[q]
            if first >= 0xC0:
                run = bank[q+1] + 1
                check(run <= remaining, 'Imported frame skip exceeds column')
                q += 2
                remaining -= run
                continue
            change = first >= 0x80
            if change:
                current = attr ^ (first & 0x7F)
            offset = q+2 if change else q
            old = tile_pair((base + word(bank, offset)) & 0xFFFF, current)
            moved = translate(old)
            tiles.append((q if change else None, offset, moved, attr_for(moved, current)))
            q = offset + 2
            remaining -= 1
    moves = {(moved - word(bank, offset)) & 0xFFFF for _, offset, moved, _ in tiles}
    check(len(moves) == 1, 'Indexed frame crosses a relative C32 range')
    new_base = moves.pop()
    new_attr = (attr & 0xFF0F) | (tiles[0][3] & 0xF0)
    struct.pack_into('>HH', bank, p+8, new_attr, new_base)
    current = new_attr
    for change, _, _, wanted in tiles:
        if change is not None:
            difference = wanted ^ new_attr
            check(difference < 0x40, 'Unexpected extended C32 frame attribute')
            bank[change] = 0x80 | difference
            current = wanted
        check(current == wanted, 'Frame tile escaped its current attribute run')
    return True


def arena_frames(bank, stock_bank):
    addresses = set()
    for p in range(0x62800, 0x72800, 4):
        address = long(bank, p) - 0x200000
        if 0xF7800 <= address < len(bank) and bank[p:p+4] != stock_bank[p:p+4]:
            addresses.add(address)
    return sum(relocate_frame(bank, p) for p in sorted(addresses))


def assemble(prefix):
    with tempfile.TemporaryDirectory() as work:
        obj, elf, binary = (Path(work) / name for name in ('remap.o', 'remap.elf', 'remap.bin'))
        subprocess.run([prefix+'as', '-m68000', '-o', obj, ASM], check=True)
        subprocess.run([prefix+'ld', '-e', 'c32_d6a2', '-Ttext', hex(CODE), '-o', elf, obj], check=True)
        subprocess.run([prefix+'objcopy', '-O', 'binary', '-j', '.text', elf, binary], check=True)
        names = subprocess.check_output([prefix+'nm', elf], text=True)
        symbols = {name: int(address, 16) for address, _, name in map(str.split, names.splitlines())}
        return symbols, binary.read_bytes()


def build(neo, prefix):
    check(sha(neo) in SOURCES, 'Expected a verified compact WHPR NEO image')
    source_p2 = neo[HEADER+2*MIB:HEADER+8*MIB]
    fixed = swap(neo[HEADER:HEADER+MIB])
    stock_bank = swap(neo[HEADER+MIB:HEADER+2*MIB])
    banks = [swap(source_p2[i*MIB:(i+1)*MIB]) for i in range(6)]
    totals = Counter(selector_pairs=selector(banks[0], *assemble(prefix)))
    for stage, number in enumerate(STAGES, 0x15):
        structure = long(fixed, 0x164D6 + stage*0x20) - 0x200000
        totals['columns'] += stage_columns(banks[number-1], structure)
    for bank in banks[1:]:
        totals['panoramas'] += panoramas(bank)
        totals['frames'] += arena_frames(bank, stock_bank)
    p2 = b''.join(map(swap, banks))
    crom = bytearray(neo[-64*MIB:])
    check(not any(crom[0x50000*TILE_SIZE:0x50400*TILE_SIZE]) and not any(crom[0x58000*TILE_SIZE:]),
          'Source transparency must be preserved')
    check(not any(crom[BLANK_TILE*TILE_SIZE:(BLANK_TILE+8)*TILE_SIZE]), 'Destination blank tiles are in use')
    for first, last, target in RELOCATIONS:
        span = slice(target*TILE_SIZE, (target+last-first)*TILE_SIZE)
        check(not any(crom[span]), 'C32 destination overwrites existing graphics')
        crom[span] = crom[first*TILE_SIZE:last*TILE_SIZE]
    result = neo[:HEADER+2*MIB] + p2 + neo[HEADER+8*MIB:-64*MIB] + crom
    print(dict(totals), 'NEO SHA-256', sha(result))
    return ips_create(source_p2, p2), result


def repack(source, path, neo, patch, corrected):
    with ZipFile(source) as bundle:
        metadata = json.loads(bundle.read('release.json'))
        entries = {name: bundle.read(name) for name in bundle.namelist()}
    check(metadata.get('neo_sha256') == sha(neo), 'The kit must correspond to the reference NEO')
    metadata['neosd_c32'] = {
        'ips_sha256': sha(patch),
        'p2_sha256': sha(neo[HEADER+2*MIB:HEADER+8*MIB]),
        'neo_sha256': sha(corrected),
    }
    entries.update({'release.json': (json.dumps(metadata, separators=(',', ':')) + '\n').encode(),
                    'neosd_c32.ips': patch, 'WHPR_Patcher.py': (ASM.parents[2] / 'patches/WHPR_Patcher.py').read_bytes()})
    readme = entries['README.txt'].decode('utf-8').partition('\nNeoSD sprite compatibility\n')[0]
    readme = (readme.rstrip('\n') + '\n\nNeoSD sprite compatibility\n'
              'The GUI checks Include NeoSD C32 export by default. You can uncheck it before patching.\n'
              'From the terminal, run WHPR_Patcher.py --apply WHP.zip --neosd.\n'
              'Copy OUT/WHPR_NeoSD_C32.neo to your NeoSD microSD card and flash it from the menu.\n'
              'See the NeoSD hardware notes at https://github.com/nic034/worldheroesperfectR#neosd.\n')
    entries['README.txt'] = readme.encode('utf-8')
    with ZipFile(path, 'x', ZIP_DEFLATED) as kit:
        for name, data in entries.items():
            info = ZipInfo(name, (2026, 12, 6, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            kit.writestr(info, data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--binutils-prefix', default='m68k-linux-gnu-')
    parser.add_argument('--kit', type=Path, help='Repackage the patch kit for this reference')
    args = parser.parse_args()
    neo = args.reference.read_bytes()
    patch, result = build(neo, args.binutils_prefix)
    args.output.mkdir()
    (args.output / 'neosd_c32.ips').write_bytes(patch)
    (args.output / 'WHPR_NeoSD_C32.neo').write_bytes(result)
    if args.kit is not None:
        repack(args.kit, args.output / 'WHPR_IPS.zip', neo, patch, result)


if __name__ == '__main__':
    main()

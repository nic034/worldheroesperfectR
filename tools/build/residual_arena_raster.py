#!/usr/bin/env python3
"""Reproduce the isolated residual-arena P2 raster corrections.

Input must be the exact published 61a2ba2 compact P2; only selector 4/5
reviewed machine-code edits are applied. All delta ranges are CPU-endian,
end-exclusive physical offsets into the word-swapped P2. The canonical ROM
is never distributed; reconstruct it locally from the usual IPS kit.
"""
import argparse
import hashlib
from pathlib import Path

P1_SHA = '868fd0df744bd149f241c48147e7880082bdb9d07f375e578a9ac19d341d9e51'
OLD_SHA = '0fee9024c0db9e07d6f201bdc421f61758c146ad1d510f29e615148451a7d1f9'
NEW_SHA = '64e99fb14d38e7adcbb80a339094883d5437b4ac0e3ed83e9284becebf01019c'
P2_SIZE = 0x600000
CHANGED_BYTES = 212
# Full linked payload identity, including bytes equal to old reservation padding.
PAYLOADS = {'spike_prefix': (4193948, 14, '5e06fbd12e67efbd7d827776e2e4ebff2c4b9a76deadbf3f9764ff3d84e1ed8f'), 'spike_class': (4160942, 82, '5a5fae36bd41643cc8c4370da3710b76a56b47cd0a320d856cfad5b0defcfb4f'), 'spike_install': (4194194, 36, 'f6e6aa08f835cff440ba8f04bffb166885743a69715060551df51df8a83b66a0'), 'spike_shim1': (4168632, 6, '89a525291ab14a2a369dcdafe82ccc9226a0cdeaa261a5246c02ec7f5376034d'), 'spike_shim2': (4168638, 6, '605a5a7a0e80376e0ebddc0b09dabdbffd0f1422af4ef51c781d42ace2dedd86'), 'spike_shim3': (4163832, 8, 'c132ec087235af82cd67e2f079ba013cc827959d562772d5e76749cd87aab391'), 'spike_shim4': (4172340, 6, '583b3672c036ccbfe6abdd86a265da50e56427d598fce80df34f36042058a9a6'), 'selector5_pad': (5212030, 32, 'cea0575d70999c563e946380b11f218ec509fbe2a90ff5f7990398660b8de0af'), 'selector5_extra': (5222348, 42, 'adb91a11d44f5361d426b9a77bacae7bd741effae1c04a4e97202962cc16a558')}
# (CPU-endian physical offset, original exact bytes, replacement exact bytes)
EDITS = (
    (0x3F7DAE, bytes.fromhex('0000'), bytes.fromhex('0480')),
    (0x3F7DB2, bytes.fromhex('00000000'), bytes.fromhex('bba20c80')),
    (0x3F7DB9, bytes.fromhex('0000'), bytes.fromhex('6e65')),
    (0x3F7DBC, bytes.fromhex('00000000'), bytes.fromhex('1dfc0480')),
    (0x3F7DC2, bytes.fromhex('000000000000'), bytes.fromhex('07f86b0e0c80')),
    (0x3F7DCB, bytes.fromhex('0000'), bytes.fromhex('e065')),
    (0x3F7DCE, bytes.fromhex('000000'), bytes.fromhex('1df060')),
    (0x3F7DD2, bytes.fromhex('0000000000000000'), bytes.fromhex('2c620440d6440c40')),
    (0x3F7DDB, bytes.fromhex('0000'), bytes.fromhex('8a65')),
    (0x3F7DDE, bytes.fromhex('0000000000000000'), bytes.fromhex('0b1a044025760c40')),
    (0x3F7DE7, bytes.fromhex('000000000000000000'), bytes.fromhex('4265100440013a0c40')),
    (0x3F7DF1, bytes.fromhex('0000000000'), bytes.fromhex('1e65064ef9')),
    (0x3F7DF7, bytes.fromhex('000000000000'), bytes.fromhex('10eaf070fe60')),
    (0x3F7DFE, bytes.fromhex('0000'), bytes.fromhex('21b2')),
    (0x3F88F8, bytes.fromhex('0000000000'), bytes.fromhex('e188e78860')),
    (0x3F88FE, bytes.fromhex('0000'), bytes.fromhex('16fc')),
    (0x3F9BB8, bytes.fromhex('000000'), bytes.fromhex('4e7160')),
    (0x3F9BBC, bytes.fromhex('0000000000'), bytes.fromhex('0294c14060')),
    (0x3F9BC2, bytes.fromhex('0000'), bytes.fromhex('03d6')),
    (0x3FAA34, bytes.fromhex('ffffffffffff'), bytes.fromhex('4e716000f5a6')),
    (0x3FFE9C, bytes.fromhex('4eb9002f9d660c2e001830056638'), bytes.fromhex('61009ec80c2e00183005660000ea')),
    (0x3FFF92, bytes.fromhex('ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff'), bytes.fromhex('0c2e00173005661640e7007c07002d7c002f7dae6b0c3d7c4a806b3a46df4ef9002fa864')),
    (0x4F877E, bytes.fromhex('00000000000000'), bytes.fromhex('0c40248867e062')),
    (0x4F8786, bytes.fromhex('0000000000000000000000000000000000'), bytes.fromhex('28460c4022f6670c4e714e714e714e7160')),
    (0x4F8798, bytes.fromhex('000000'), bytes.fromhex('ff4860')),
    (0x4F879C, bytes.fromhex('0000'), bytes.fromhex('2848')),
    (0x4F9FF5, bytes.fromhex('f0'), bytes.fromhex('04')),
    (0x4F9FFA, bytes.fromhex('ffffffff'), bytes.fromhex('6000e782')),
    (0x4FAFCC, bytes.fromhex('ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff'), bytes.fromhex('0c4027d4670c0c4028c867064ef9002f86e04ef9002f9ff67000302f0002e248064082014ef9002f9fb0')),
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def word_swap(data):
    require(len(data) % 2 == 0, 'Expected even-length 68000 image')
    result = bytearray(len(data))
    result[::2], result[1::2] = data[1::2], data[::2]
    return bytes(result)


def apply_edits(cpu, edits=EDITS):
    """Guard every exact old-byte run, range, size and selector."""
    require(len(cpu) == P2_SIZE, 'Unexpected compact P2 length')
    result = bytearray(cpu)
    last = 0
    for start, old, new in edits:
        end = start + len(old)
        require(old and len(old) == len(new) and all(a != b for a,b in zip(old,new)),
                'Every byte in a delta run must differ')
        require(last <= start < end <= len(cpu), 'Overlapping or invalid ordered delta run')
        require(start // 0x100000 in (3,4) and (end-1)//0x100000 == start//0x100000,
                'Delta outside selector 4/5 or crosses a bank')
        require(cpu[start:end] == old, f'Unexpected bytes at P2 CPU offset {start:#x}')
        result[start:end] = new
        last = end
    changed = frozenset(i for i,(before,after) in enumerate(zip(cpu,result)) if before != after)
    expected = frozenset(i for start,old,new in edits for i in range(start,start+len(old)))
    require(changed == expected, 'Unexpected changed-byte set')
    return bytes(result)


def verify_payload(cpu, spec, assembled):
    start, size, wanted = spec
    payload = cpu[start:start+size]
    require(len(payload) == size and hashlib.sha256(payload).hexdigest() == wanted,
            'Unexpected linked raster payload identity')
    require(assembled is None or assembled == payload,
            'Assembled raster bytes do not match the reviewed payload')


def correct(p1, p2, assembled=None):
    require(len(p1) == 0x200000 and hashlib.sha256(p1).hexdigest() == P1_SHA,
            'Expected the published 61a2ba2 fixed P1')
    require(len(p2) == P2_SIZE and hashlib.sha256(p2).hexdigest() == OLD_SHA,
            'Expected the published 61a2ba2 compact P2')
    cpu = apply_edits(word_swap(p2))
    assembled = {} if assembled is None else assembled
    require(set(assembled) <= set(PAYLOADS), 'Unknown linked raster payload name')
    for name,spec in PAYLOADS.items():
        verify_payload(cpu, spec, assembled.get(name))
    result = word_swap(cpu)
    require(sum(len(old) for _,old,_ in EDITS) == CHANGED_BYTES, 'Unexpected delta byte count')
    require(hashlib.sha256(result).hexdigest() == NEW_SHA, 'Unexpected residual-arena P2 output checksum')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('p1', type=Path)
    parser.add_argument('p2', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--payload', nargs=2, action='append', metavar=('NAME','PATH'),
                        help='Optional linked assembly bytes (repeatable); names: '+', '.join(PAYLOADS))
    args = parser.parse_args()
    assembled = {name:Path(path).read_bytes() for name,path in (args.payload or [])}
    require(len(assembled)==len(args.payload or []), 'Duplicate payload name')
    corrected = correct(args.p1.read_bytes(), args.p2.read_bytes(), assembled)
    with args.output.open('xb') as f:
        f.write(corrected)

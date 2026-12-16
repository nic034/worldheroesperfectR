#!/usr/bin/env python3
"""Build a guarded Jungle BE1C/BE1E SCB2 classifier extension.

Input: the published narrow Jungle P1/P2 revision. Only selector 4's existing
stage-specific installer and its reserved FF tail are writable. No changes
to fixed P1, the native IRQ, other P2 banks, or other stage installation code.
The optional assembled payload from src/asm/jungle_be1_raster.s must match
the deterministic encoding at CPU address 0x2ffe9c.
"""
import argparse
import hashlib
from pathlib import Path

P1_SHA = '868fd0df744bd149f241c48147e7880082bdb9d07f375e578a9ac19d341d9e51'
P2_SHA = 'a5b7d5567ebf4dd08e32be4e9191f571ba9a08dd041c8a9dddd4edc0a2da62f4'
NEW_SHA = '0fee9024c0db9e07d6f201bdc421f61758c146ad1d510f29e615148451a7d1f9'
PAYLOAD_SHA = 'c97e08b353e2358f7fe704458af2154eb0e07f720ffb3d84c543a55f06346b9b'
BANK_SIZE = 0x100000
BANK_START = 3 * BANK_SIZE
HOOK = 0xF8E10
OLD_HOOK = bytes.fromhex('4eb9002ffe9c')
BUSY_COMPARE = 0xF9E18
OLD_COMPARE = bytes.fromhex('0c800000eac6')
NATIVE_CLASSIFIER = 0xF9E3E
OLD_NATIVE = bytes.fromhex('202f000a04800000bba20c800000006e6446')
CAVE = 0xFFE9C
CAVE_END = 0xFFFC0
OLD_INSTALL = bytes.fromhex(
    '4eb9002f9d660c2e00183005663840e7007c07003d7c030105322d7c0002f1a06a8e'
    '3d7c4ef96a8c2d7c0002f1fa6b0c2d7c0002f2b06abc3d7c4ef96aba3d7ce9cc6b1c46df4ef9002fa864')
OLD_POINTER = bytes.fromhex('2d7c0002f1fa6b0c')
NEW_POINTER = bytes.fromhex('2d7c002ffee86b0c')
NEW_INSTALL = OLD_INSTALL.replace(OLD_POINTER, NEW_POINTER)
CLASSIFIER = 0x2F1FA
CLASSIFIER_END = 0x2F288
BE_BRANCH = 0x2F23C - CLASSIFIER
OLD_BE_BRANCH = bytes.fromhex('6524')
NEW_BE_BRANCH = bytes.fromhex('654a')
TAIL = bytes.fromhex('0c40020e640c0440020ae248d044904560e4064000704ef9002f9e48')
PAYLOAD_SIZE = 246
PHYSICAL_DIFF = frozenset((0x3FFEC6, 0x3FFEC8, 0x3FFEC9)) | frozenset(range(0x3FFEE8, 0x3FFF92))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def word_swap(data):
    require(len(data) % 2 == 0, 'Expected even-length 68000 image')
    result = bytearray(len(data))
    result[::2], result[1::2] = data[1::2], data[::2]
    return bytes(result)


def expected_payload(classifier):
    """Derive the encoding from the pinned P1 helper and known extension."""
    require(len(classifier) == CLASSIFIER_END - CLASSIFIER, 'Unexpected P1 helper size')
    require(classifier[BE_BRANCH:BE_BRANCH + 2] == OLD_BE_BRANCH,
            'Unexpected P1 BE branch')
    require(len(OLD_INSTALL) == 76 and OLD_INSTALL.count(OLD_POINTER) == 1
            and len(NEW_INSTALL) == len(OLD_INSTALL), 'Unexpected installer encoding')
    clone = bytearray(classifier)
    clone[BE_BRANCH:BE_BRANCH + 2] = NEW_BE_BRANCH
    payload = NEW_INSTALL + clone + TAIL
    require(len(payload) == PAYLOAD_SIZE and CAVE + len(payload) <= CAVE_END,
            'Jungle classifier exceeds reserved bank tail')
    return bytes(payload)


def patch_bank(bank, classifier, assembled=None):
    """Patch one CPU-endian selector-4 bank; fail if any assumption differs."""
    require(len(bank) == BANK_SIZE, 'Expected one complete selector-4 bank')
    require(bank[HOOK:HOOK + len(OLD_HOOK)] == OLD_HOOK, 'Unexpected selector-4 install hook')
    require(bank[BUSY_COMPARE:BUSY_COMPARE + len(OLD_COMPARE)] == OLD_COMPARE,
            'Unexpected native raster comparator')
    require(bank[NATIVE_CLASSIFIER:NATIVE_CLASSIFIER + len(OLD_NATIVE)] == OLD_NATIVE,
            'Unexpected native raster classifier')
    require(bank[CAVE:CAVE + len(OLD_INSTALL)] == OLD_INSTALL, 'Unexpected Jungle installer')
    tail = CAVE + len(OLD_INSTALL)
    require(bank[tail:CAVE_END] == b'\xff' * (CAVE_END - tail),
            'Selector-4 reserved tail is occupied')
    payload = expected_payload(classifier)
    require(assembled is None or assembled == payload,
            'Assembled payload does not match expected Jungle classifier')
    updated = bytearray(bank)
    updated[CAVE:CAVE + len(payload)] = payload
    return bytes(updated)


def correct(p1, p2, assembled=None):
    """Update P2 only, with exact pinned input, output and changed-byte guards."""
    require(len(p1) == 2 * BANK_SIZE and digest(p1) == P1_SHA,
            'Expected preceding fixed P1')
    require(len(p2) == 6 * BANK_SIZE and digest(p2) == P2_SHA,
            'Expected preceding compact Jungle P2')
    fixed = word_swap(p1)
    classifier = fixed[CLASSIFIER:CLASSIFIER_END]
    payload = expected_payload(classifier)
    require(digest(payload) == PAYLOAD_SHA, 'Unexpected Jungle classifier payload checksum')
    end = BANK_START + BANK_SIZE
    bank = word_swap(p2[BANK_START:end])
    result = p2[:BANK_START] + word_swap(patch_bank(bank, classifier, assembled)) + p2[end:]
    changed = frozenset(i for i, (old, new) in enumerate(zip(p2, result)) if old != new)
    require(len(result) == len(p2) and changed == PHYSICAL_DIFF, 'Unexpected Jungle P2 changed-byte set')
    require(digest(result) == NEW_SHA, 'Jungle BE1C/BE1E P2 output checksum mismatch')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('p1', type=Path)
    parser.add_argument('p2', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--payload', type=Path, help='Optional assembled source for exact cross-check')
    args = parser.parse_args()
    corrected = correct(args.p1.read_bytes(), args.p2.read_bytes(),
                        args.payload.read_bytes() if args.payload else None)
    with args.output.open('xb') as f:
        f.write(corrected)

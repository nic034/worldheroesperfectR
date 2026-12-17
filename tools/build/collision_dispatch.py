#!/usr/bin/env python3
"""Read-only collision-reader ABI audit and ROM-free split-page route model.

Recognizes explicit absolute references in the pinned compact program.
Does not prove complete reachability, ownership, or timing neutrality, nor
emit hooks, ROM content, collision records, or enable a new fighter.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import struct
from zipfile import ZipFile

from attack_contract import (
    ATTACK_ROW_BYTES, ATTACKS_PER_GROUP, BANK_END, BANK_SIZE, BANK_START,
    COLLISION_BASE, COLLISION_POINTER_END, COLLISION_SITE,
    COMBAT_WINDOWS, NATIVE_AND_SYSTEM_ATTACK_COUNT, P1, P2, PROTECTED_RANGES,
    audit_attack_layout,
)
from preview_rom import word_swap
from roster_integration_audit import RELEASE_PROGRAM
from roster_allocation_audit import BANK_EXCLUSIONS, common_runs, subtract_intervals, word_aligned

NATIVE_COUNT = NATIVE_AND_SYSTEM_ATTACK_COUNT
EXTENSION_END = NATIVE_COUNT + ATTACKS_PER_GROUP
PAGE_BYTES = ATTACKS_PER_GROUP * 4
MASKED_LIMIT = 0x07FF
BANK_READER = 0x201E96


def _require(condition, detail):
    if not condition:
        raise ValueError(detail)


def _u16(value, label):
    _require(type(value) is int and 0 <= value <= 0xFFFF, label)
    return value


def _words(*words):
    return struct.pack('>' + 'H' * len(words), *words)


@dataclass(frozen=True)
class CollisionABI:
    site: int
    address_register: int
    index_register: int
    source_register: int | None
    source_offset: int | None
    scaling: str
    base_mode: str = 'header'
    pre_scaled: bool = False
    mask: int | None = None
    a0_setup: int | None = None

    @property
    def source_description(self):
        if self.source_register is None:
            return f'D{self.index_register}.W on entry before index scaling'
        return f'0x{self.source_offset:04X}(A{self.source_register})'

    @property
    def extension_reachable_by_index(self):
        return self.mask is None

    def index_setup(self):
        """Construct only the instruction forms independently decoded here."""
        d = self.index_register
        out = b''
        if self.source_register is not None:
            out += _words(0x3028 | (d << 9) | self.source_register, self.source_offset)
        if self.mask is not None:
            out += _words(0x0240 | d, self.mask)
        if self.scaling == 'shift_word_twice':
            out += _words(0xE548 | d)
        elif self.scaling == 'double_word_twice':
            instruction = 0xD040 | (d << 9) | d
            out += _words(instruction, instruction)
        else:
            raise ValueError('unknown collision index arithmetic')
        return out

    def checked_context(self):
        """Return the decoded sequence's start and expected instruction forms."""
        a, d = self.address_register, self.index_register
        if self.base_mode == 'header':
            base = _words(0x2079 | (a << 9), COLLISION_SITE >> 16, COLLISION_SITE & 0xFFFF)
        elif self.base_mode == 'literal':
            base = _words(0x41F9 | (a << 9), COLLISION_BASE >> 16, COLLISION_BASE & 0xFFFF)
        else:
            raise ValueError('unknown collision base instruction')
        load = _words(0x2070 | (a << 9) | a, d << 12)
        setup = b'' if self.a0_setup is None else _words(0x206C, self.a0_setup)
        index = self.index_setup()
        if self.pre_scaled:
            _require(not setup, 'unexpected setup before pre-scaled reader')
            return self.site - len(index), index + base + load
        return self.site, base + setup + index + load

    def report(self):
        begin, instructions = self.checked_context()
        return {
            'base_site': hex(self.site),
            'base_instruction': ('MOVEA.L (absolute long),An'
                                 if self.base_mode == 'header' else 'LEA (absolute long),An'),
            'base_operand': hex(COLLISION_SITE if self.base_mode == 'header' else COLLISION_BASE),
            'address_register': f'A{self.address_register}',
            'index_register': f'D{self.index_register}.W',
            'index_source': self.source_description,
            'index_scaling': self.scaling,
            'pre_scaled_at_base': self.pre_scaled,
            'index_mask': hex(self.mask) if self.mask is not None else None,
            'index_can_encode_group20': self.extension_reachable_by_index,
            'a0_setup_from_a4': self.a0_setup,
            'pointer_fetch': f'MOVEA.L (A{self.address_register},D{self.index_register}.W),A{self.address_register}',
            'checked_begin': hex(begin),
            'checked_end_exclusive': hex(begin + len(instructions)),
            'checked_instruction_sha256': hashlib.sha256(instructions).hexdigest(),
        }


# Explicit absolute base loads, not a proof of all indirect readers.
# 0x495EC loads the header after index preparation. Seven masked
# sequences have not been proven unreachable in normal gameplay.
S = 'shift_word_twice'
D = 'double_word_twice'
FIXED_READERS = (
    CollisionABI(0x03A78C, 2, 0, 5, 0x60F8, D),
    CollisionABI(0x0495EC, 1, 0, 0, 0x60F8, S, pre_scaled=True),
    CollisionABI(0x049B8E, 1, 1, 5, 0x60F8, S),
    CollisionABI(0x04BBAE, 1, 1, 5, 0x60F8, S),
    CollisionABI(0x04BCB4, 2, 1, 0, 0x60F8, S),
    CollisionABI(0x04BCC4, 1, 1, 5, 0x60F8, S),
    CollisionABI(0x04C258, 2, 0, 5, 0x60F8, D),
    CollisionABI(0x04C28E, 3, 0, 0, 0x60F8, D),
    CollisionABI(0x04DAC8, 1, 0, 5, 0x0040, S),
    CollisionABI(0x04DAD8, 2, 0, 0, 0x60F8, S),
    CollisionABI(0x04DB12, 1, 1, 5, 0x0040, S),
    CollisionABI(0x04DB46, 1, 1, 5, 0x0040, S),
    CollisionABI(0x04DB92, 2, 5, 0, 0x0040, S),
    CollisionABI(0x057590, 1, 0, 4, 0x0016, D, mask=MASKED_LIMIT),
    CollisionABI(0x057644, 1, 0, 4, 0x0016, D, mask=MASKED_LIMIT, a0_setup=8),
    CollisionABI(0x05767A, 1, 0, 4, 0x0016, D, mask=MASKED_LIMIT, a0_setup=12),
    CollisionABI(0x057752, 1, 0, 4, 0x0016, D, mask=MASKED_LIMIT, a0_setup=8),
    CollisionABI(0x057792, 1, 0, 4, 0x0016, D, mask=MASKED_LIMIT, a0_setup=12),
    CollisionABI(0x057AB6, 1, 0, 4, 0x0016, D, mask=MASKED_LIMIT),
    CollisionABI(0x057DCA, 1, 0, 4, 0x0016, D, mask=MASKED_LIMIT),
)
DIRECT_BANK_READER = CollisionABI(BANK_READER, 0, 0, None, None, D,
                                  base_mode='literal', pre_scaled=True)
ABIS = FIXED_READERS + (DIRECT_BANK_READER,)


def _literal_sites(data, operand, base):
    """Report all occurrences, including odd-aligned matches."""
    needle = operand.to_bytes(4, 'big')
    hits, start = [], 0
    while True:
        where = data.find(needle, start)
        if where == -1:
            return tuple(hits)
        hits.append(base + where)
        start = where + 1


def _check_reader(data, abi, base):
    where, expected = abi.checked_context()
    offset = where - base
    _require(0 <= offset < offset + len(expected) <= len(data)
             and offset % 2 == 0 and data[offset:offset + len(expected)] == expected,
             f'collision ABI mismatch at {abi.site:#x}')


def common_page_screen(windows):
    """Padding-only candidate count; never grants ownership of a page."""
    begin, instructions = DIRECT_BANK_READER.checked_context()
    exclusions = (*PROTECTED_RANGES, (begin, begin + len(instructions)),
                  *((a, b) for a, b, _ in BANK_EXCLUSIONS))
    runs = word_aligned(subtract_intervals(common_runs(list(windows.values())), exclusions))
    pages = [(a, b) for a, b in runs if b - a >= PAGE_BYTES]
    return {
        'common_page_sized_uniform_runs': len(pages),
        'largest_common_uniform_run_bytes': max((b - a for a, b in runs), default=0),
        'page_sized_run_intervals': [
            {'start': hex(a), 'end_exclusive': hex(b), 'bytes': b - a}
            for a, b in pages
        ],
        'ownership_proven': False,
        'candidate_selected': False,
    }


def audit_collision_readers(fixed, windows, selector_bank):
    """Verify recognized explicit literals and six identical bank readers.

    selector_bank is bank 1, scanned as well even though it is not combat.
    Exact full-program hashes are checked by load_program() for real input.
    """
    _require(isinstance(fixed, bytes) and len(fixed) == BANK_SIZE,
             'fixed P1 must be an immutable 1 MiB CPU-order window')
    _require(isinstance(selector_bank, bytes) and len(selector_bank) == BANK_SIZE,
             'selector bank must be an immutable 1 MiB CPU-order window')
    # Reuse the complete directory and 2,560 native collision pointer audit.
    audit_attack_layout(windows)
    for abi in FIXED_READERS:
        _check_reader(fixed, abi, 0)
    _require(_literal_sites(fixed, COLLISION_SITE, 0)
             == tuple(abi.site + 2 for abi in FIXED_READERS),
             'unexpected collision-header literal in fixed P1')
    _require(not _literal_sites(fixed, COLLISION_BASE, 0),
             'unexpected collision-base literal in fixed P1')
    _require(not _literal_sites(selector_bank, COLLISION_SITE, BANK_START)
             and not _literal_sites(selector_bank, COLLISION_BASE, BANK_START),
             'unexpected collision literal in selector bank')
    for selector, bank in windows.items():
        _check_reader(bank, DIRECT_BANK_READER, BANK_START)
        _require(not _literal_sites(bank, COLLISION_SITE, BANK_START),
                 f'selector {selector}: unexpected header literal')
        _require(_literal_sites(bank, COLLISION_BASE, BANK_START)
                 == (COLLISION_SITE, DIRECT_BANK_READER.site + 2),
                 f'selector {selector}: unexpected collision-base literal')
    return {
        'status': 'EXPLICIT_READER_GEOMETRY_ONLY',
        'fixed_header_readers': len(FIXED_READERS),
        'masked_fixed_readers': sum(not abi.extension_reachable_by_index for abi in FIXED_READERS),
        'bank_direct_readers_per_combat_window': 1,
        'physical_explicit_reader_instances': len(FIXED_READERS) + len(COMBAT_WINDOWS),
        'selector_bank_literal_hits': 0,
        'combined_relocation_requires_direct_literal_retarget': True,
        'fixed_readers': [abi.report() for abi in FIXED_READERS],
        'direct_reader': DIRECT_BANK_READER.report(),
        'combat_windows': list(COMBAT_WINDOWS),
        'native_collision_entries': NATIVE_COUNT,
        'group20_page_entries': ATTACKS_PER_GROUP,
        'group20_page_bytes': PAGE_BYTES,
        'group20_attack_rows_bytes_per_window': ATTACK_ROW_BYTES,
        'split_reservations_bytes_per_window': PAGE_BYTES + ATTACK_ROW_BYTES,
        'combined_reservations_bytes_per_window': EXTENSION_END * 4 + ATTACK_ROW_BYTES,
        'reservation_savings_bytes_per_window': NATIVE_COUNT * 4,
        'common_page_screen': common_page_screen(windows),
        'ownership_proven': False,
        'masked_reader_reachability_resolved': False,
        'indirect_reader_reachability_proven': False,
        'runtime_timing_measured': False,
        'activation_allowed': False,
        'rom_written': False,
        'limitations': [
            'A direct literal inventory is not proof of all indirect or computed readers.',
            'Seven masked readers need semantic qualification; removing their mask may corrupt native packed indices.',
            'Split dispatch needs conditional routing or an independently qualified alternative; its original cycle cost is not zero.',
            'The same CPU page address is needed in all six banks for the simple biased-base model.',
            'Reservation sizes exclude code, collision records, and any additional extension data.',
        ],
    }


def load_program(source: Path):
    with ZipFile(source / 'whpdm.zip') as archive:
        raw_p1, raw_p2 = archive.read(P1), archive.read(P2)
    _require((hashlib.sha1(raw_p1).hexdigest(), hashlib.sha1(raw_p2).hexdigest())
             == RELEASE_PROGRAM, 'unsupported program pair; re-audit collision readers')
    _require(len(raw_p1) == 2 * BANK_SIZE and len(raw_p2) == 6 * BANK_SIZE,
             'unexpected compact program layout')
    p1, p2 = bytes(word_swap(raw_p1)), bytes(word_swap(raw_p2))
    fixed, selector = p1[:BANK_SIZE], p2[:BANK_SIZE]
    windows = {key: p1[BANK_SIZE:] if key == 0
               else p2[(key - 1) * BANK_SIZE:key * BANK_SIZE] for key in COMBAT_WINDOWS}
    return fixed, windows, selector


@dataclass(frozen=True)
class SplitCollisionLayout:
    """A synthetic same-address page in every combat window, not ownership."""

    page_start: int

    def __post_init__(self):
        a = self.page_start
        _require(type(a) is int and a % 2 == 0 and BANK_START <= a < a + PAGE_BYTES <= BANK_END,
                 'page must be a word-aligned, 512-byte bank interval')
        begin, instructions = DIRECT_BANK_READER.checked_context()
        for low, high in (*PROTECTED_RANGES, (begin, begin + len(instructions))):
            _require(not (a < high and low < a + PAGE_BYTES),
                     'page overlaps known protected bank region')

    @property
    def biased_base(self):
        # Original MOVEA.L (An,Dn.W) continues with the full index * 4.
        # The artificial base is not dereferenced before adding that index.
        return self.page_start - NATIVE_COUNT * 4


@dataclass(frozen=True)
class Route:
    effective_index: int
    index_word: int
    base: int
    pointer_address: int
    masked: bool
    base_ccr_preserved: bool
    activation_allowed: bool = False


def route_collision(layout, abi, raw_attack_word, *, extension=False):
    """Pure arithmetic using original low-word index scaling.

    Supply the word before scaling, including for the two pre-scaled sites.
    Packed/flagged native words at masked readers retain their historical low
    11-bit interpretation; the model refuses new-group intent at those sites
    rather than silently aliasing to an old slot. This does not qualify the
    provenance of those words or generated machine code.
    """
    _require(isinstance(layout, SplitCollisionLayout), 'expected split collision layout')
    _require(abi in ABIS, 'unknown collision reader')
    _require(type(extension) is bool, 'extension intent must be explicit')
    raw = _u16(raw_attack_word, 'attack word outside unsigned 16-bit range')
    if extension:
        _require(abi.extension_reachable_by_index,
                 'masked collision reader cannot select the extension')
        _require(NATIVE_COUNT <= raw < EXTENSION_END, 'attack outside group20')
        index, base = raw, layout.biased_base
    else:
        index = raw if abi.mask is None else raw & abi.mask
        _require(index < NATIVE_COUNT, 'native collision index outside existing directory')
        base = COLLISION_BASE
    index_word = (index * 4) & 0xFFFF
    # Brief extension word uses signed Dn.W; all qualified indices fit < 0x8000.
    displacement = index_word if index_word < 0x8000 else index_word - 0x10000
    address = base + displacement
    if extension:
        _require(layout.page_start <= address < layout.page_start + PAGE_BYTES,
                 'extension escaped page')
    else:
        _require(COLLISION_BASE <= address < COLLISION_POINTER_END,
                 'native lookup escaped directory')
    return Route(index, index_word, base, address, abi.mask is not None, True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Patcher OUT folder')
    parser.add_argument('--report', type=Path, help='write new JSON report, never overwrite')
    args = parser.parse_args()
    report = json.dumps(audit_collision_readers(*load_program(args.source)), indent=2) + '\n'
    if args.report:
        with args.report.open('x', encoding='utf-8') as stream:
            stream.write(report)
    else:
        print(report, end='')


if __name__ == '__main__':
    main()

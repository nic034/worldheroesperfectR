#!/usr/bin/env python3
"""Lossless original extension-row codec; no production hooks or ROM writes.

A descriptor is an exact canonical 24-bit script address followed by one class byte.
A dictionary of 1..256 descriptors is indexed by 4-bit (<=16) or byte IDs.
The alternate value-read ABI is NOT a drop-in replacement for a base-load ABI.
"""
from __future__ import annotations
from dataclasses import dataclass
import struct
from fighter_contract import StateRow, STATES_PER_FIGHTER
from roster_capacity_gate import can_pack, load_evidence, pair


def require(ok, message):
    if not ok:
        raise ValueError(message)


@dataclass(frozen=True)
class PackedRow:
    indices: bytes
    entries: tuple[int,...]
    nibble: bool

    def __post_init__(self):
        require(type(self.nibble) is bool and type(self.indices) is bytes,'invalid index type')
        entries = tuple(self.entries)
        n = len(entries)
        require(1 <= n <= (16 if self.nibble else 256), 'dictionary capacity')
        require(len(self.indices) == STATES_PER_FIGHTER//(2 if self.nibble else 1),'index length')
        require(all(type(v) is int and 0 <= v <= 0xffffffff for v in entries),'invalid descriptor')
        require(len(set(entries))==n,'noncanonical duplicate descriptors')
        ids = self.ids()
        require(all(i<n for i in ids) and set(ids)==set(range(n)),'invalid or unused dictionary ID')
        if self.nibble:
            require(n<=16,'nibble dictionary overflow')
        # Reuse the established syntactic pointer/class contract.
        StateRow(tuple(entries[i]&0xff for i in ids),tuple(entries[i]>>8 for i in ids))
        object.__setattr__(self,'entries',entries)

    def ids(self):
        if self.nibble:
            return tuple(i for b in self.indices for i in (b>>4,b&15))
        return tuple(self.indices)

    def decode(self):
        ids = self.ids()
        return StateRow(tuple(self.entries[i]&0xff for i in ids),
                        tuple(self.entries[i]>>8 for i in ids))

    def pages(self, page_entries):
        require(type(page_entries) is int and 1<=page_entries<=60,'page size outside fixed-screen limit')
        return tuple(b''.join(struct.pack('>I',v) for v in self.entries[i:i+page_entries])
                     for i in range(0,len(self.entries),page_entries))

    def index_pages(self):
        return (self.indices,) if self.nibble else (self.indices[:192],self.indices[192:])


def encode(row):
    require(isinstance(row,StateRow),'expected validated StateRow')
    dictionary = {}
    ids = []
    for c,p in zip(row.classes,row.pointers):
        require(0 < p <= 0xffffff,'noncanonical 24-bit pointer')
        descriptor = p<<8 | c
        if descriptor not in dictionary:
            require(len(dictionary)<256,'more than 256 different descriptors; no lossless index encoding')
            dictionary[descriptor] = len(dictionary)
        ids.append(dictionary[descriptor])
    nibble = len(dictionary)<=16
    indices = bytes((ids[i]<<4)|ids[i+1] for i in range(0,len(ids),2)) if nibble else bytes(ids)
    return PackedRow(indices,tuple(dictionary),nibble)


def decoder_assembly(n, nibble, page_entries, index_bases, dictionary_bases):
    """Original MC68000 value ABI: D0.W local index, D1.L class, A0.L pointer.

    All other registers and SR preserved; invalid index/ID returns D1=-1,
    A0=0. Caller must check that sentinel. Pointer content still needs separate
    ownership and integrity qualification. Assembly only; no installation.
    """
    require(type(n) is int and 1<=n<=(16 if nibble else 256),'invalid count')
    require(type(nibble) is bool and type(page_entries) is int and 1<=page_entries<=60,'invalid page type')
    require(len(index_bases)==(1 if nibble else 2) and
            len(dictionary_bases)==(n+page_entries-1)//page_entries,'wrong base count')
    intervals = [(a,a+192) for a in index_bases]
    intervals += [(a,a+4*min(page_entries,n-i*page_entries)) for i,a in enumerate(dictionary_bases)]
    # Fixed window only; each independently located table must be disjoint.
    require(all(type(a) is int and 0<=a<z<=0x100000 and a%2==0 for a,z in intervals),'bad table span')
    require(all(z<=b for (_,z),(b,_) in zip(sorted(intervals),sorted(intervals)[1:])),'overlapping table spans')
    lines = ['.text','.globl _start','_start:', 'move.w %sr,-(%sp)','move.l %d2,-(%sp)',
             'moveq #0,%d1','move.w %d0,%d1','cmpi.w #384,%d1','bcc.w reject']
    if nibble:
        lines += ['lsr.w #1,%d1',f'lea 0x{index_bases[0]:x},%a0',
                  'move.b (%a0,%d1.w),%d1','btst #0,%d0','bne.s low_nibble',
                  'lsr.b #4,%d1','low_nibble:','andi.w #15,%d1']
    else:
        lines += ['cmpi.w #192,%d1','bcc.s second_index',
                  f'lea 0x{index_bases[0]:x},%a0','bra.s read_index',
                  'second_index:','subi.w #192,%d1',f'lea 0x{index_bases[1]:x},%a0',
                  'read_index:','move.b (%a0,%d1.w),%d1']
    lines += [f'cmpi.w #{n},%d1','bcc.w reject']
    for i,base in enumerate(dictionary_bases):
        if i+1<len(dictionary_bases):
            lines += [f'cmpi.w #{page_entries},%d1',f'bcc.s next_{i}',
                      f'lea 0x{base:x},%a0','bra.w load',
                      f'next_{i}:',f'subi.w #{page_entries},%d1']
        else:
            lines += [f'lea 0x{base:x},%a0']
    lines += ['load:','lsl.w #2,%d1','move.l (%a0,%d1.w),%d2','moveq #0,%d1',
              'move.b %d2,%d1','lsr.l #8,%d2','movea.l %d2,%a0',
              'done:','move.l (%sp)+,%d2','move.w (%sp)+,%sr','rts',
              'reject:','moveq #-1,%d1','suba.l %a0,%a0','bra.s done']
    return '\n'.join(lines)+'\n'


def plain_assembly(class_base, pointer_base):
    return f'''.text
.globl _start
_start:
move.w %sr,-(%sp)
move.l %d2,-(%sp)
moveq #0,%d2
move.w %d0,%d2
cmpi.w #384,%d2
bcc.s reject
lea 0x{class_base:x},%a0
moveq #0,%d1
move.b (%a0,%d2.w),%d1
lea 0x{pointer_base:x},%a0
lsl.w #2,%d2
movea.l (%a0,%d2.w),%a0
done:
move.l (%sp)+,%d2
move.w (%sp)+,%sr
rts
reject:
moveq #-1,%d1
suba.l %a0,%a0
bra.s done
'''


def fixed_screen_capacities():
    """Only historical top-12 subset, excluding new live/unresolved ranges."""
    alloc, tail = load_evidence('allocation'),load_evidence('fixed-tail')
    require(all(alloc[k]==tail[k] for k in ('p1_sha256','p2_sha256')),'source mismatch')
    blocked = [pair(t['table']) for t in tail['decoded_indexed_tables']]
    blocked.append(pair(tail['unresolved_padding']))
    runs = [pair(r) for r in alloc['fixed_after_exclusions']['largest_candidate_intervals']]
    return tuple(b-a for a,b in runs if not any(a<d and c<b for c,d in blocked))


def budget(row, page_entries, decoder_bytes):
    require(type(decoder_bytes) is int and decoder_bytes>0 and decoder_bytes%2==0,'bad decoder size')
    blocks = [*(len(p) for p in row.index_pages()),*(len(p) for p in row.pages(page_entries)),decoder_bytes]
    capacities = fixed_screen_capacities()
    return {'distinct_descriptors':len(row.entries),'index_bits':4 if row.nibble else 8,
            'page_entries':page_entries,'decoder_bytes':decoder_bytes,
            'data_bytes':sum(blocks[:-1]),'total_bytes':sum(blocks),
            'blocks':blocks,'reported_candidate_capacities':capacities,
            'geometric_fit_reported_subset':can_pack(blocks,capacities),
            'owned_bytes':0,'activation_allowed':False}


def synthetic_row(n):
    """Distinct original test descriptors, deliberately repeated across 384 states."""
    require(type(n) is int and 1<=n<=384,'bad synthetic count')
    ids = tuple(i%n for i in range(STATES_PER_FIGHTER))
    return StateRow(tuple((i*37+7)%64 for i in ids),
                    tuple(0x80000+2*i if i%2==0 else 0x220000+2*i for i in ids))

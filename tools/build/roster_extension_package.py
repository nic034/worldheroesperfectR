#!/usr/bin/env python3
"""Joint, read-only extension package preflight for original/authorized data.

The output is an in-memory list of payloads and a report, never a game ROM or
an activation decision. Every grant is bound to the exact input-region hash.
Evidence hashes are external references, not proof of unused memory.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
import struct
import sys
import subprocess
import tempfile
from typing import Mapping, Sequence

from attack_contract import (COMBAT_WINDOWS, DIRECTORIES, ATTACKS_PER_GROUP,
                             NATIVE_AND_SYSTEM_ATTACK_COUNT)
from fighter_contract import (StateRow, ScriptReservation, ScriptPayload,
                              validate_state_contract, FIXED_WINDOW, RESERVED_FIGHTER)
from fighter_sprite_contract import TileReservation, TilePayload, validate_sprite_contract
from roster_capacity_gate import Span, REGIONS, validate_placement, valid_span, overlaps, known_protected_spans
from roster_state_compaction import encode, decoder_assembly

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"art"))
from fighter_tiles import FlipAtlas

# The remaining categories cannot be inferred merely from a validated state row.
AUXILIARY = ('portrait_and_selection_assets','palette_assets','body_collision_data',
             'input_commands','cpu_ai','audio_assets_and_dispatch','name_victory_and_ending_assets')
PURPOSES = ('state','script','combat',*AUXILIARY)


def need(ok,message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(value):
    return isinstance(value,str) and re.fullmatch(r'[0-9a-f]{64}',value) is not None


def region(window):
    if window == FIXED_WINDOW:
        return 'fixed'
    need(type(window) is int and window in COMBAT_WINDOWS,'not a combat window')
    return f'bank{window}'


@dataclass(frozen=True)
class Payload:
    span: Span
    purpose: str
    data: bytes

    def __post_init__(self):
        valid_span(self.span)
        need(self.purpose in (*PURPOSES,'sprites'),'unknown payload purpose')
        need(type(self.data) is bytes and len(self.data)==self.span.end-self.span.start,
             'payload length differs from its explicit interval')


@dataclass(frozen=True)
class Grant:
    span: Span
    purpose: str
    source_sha256: str
    evidence_sha256: str

    def __post_init__(self):
        valid_span(self.span)
        need(self.purpose in PURPOSES and self.span.region!='sprites','invalid grant purpose')
        if self.purpose=='script':
            need(self.span.region=='fixed' or self.span.region.startswith('bank'),'script grant must be in program ROM')
        need(digest(self.source_sha256) and digest(self.evidence_sha256),'invalid grant fingerprint')


@dataclass(frozen=True)
class CompactPlacement:
    page_entries: int
    index_bases: tuple[int,...]
    dictionary_bases: tuple[int,...]
    decoder_origin: int
    state_gate_origin: int
    collision_gate_origin: int


def assemble_decoder(source, prefix='m68k-linux-gnu-'):
    """Assemble the exact emitted source; reject link-time relocations."""
    with tempfile.TemporaryDirectory(prefix='roster-extension-') as tmp:
        path=Path(tmp)
        asm,obj,raw=path/'helper.s',path/'helper.o',path/'helper.bin'
        asm.write_text(source)
        subprocess.run([prefix+'as','-m68000','-o',str(obj),str(asm)],check=True)
        relocs=subprocess.check_output([prefix+'objdump','-r',str(obj)],text=True)
        need('RELOCATION RECORDS' not in relocs,'unresolved decoder relocation')
        subprocess.run([prefix+'objcopy','-O','binary','-j','.text',str(obj),str(raw)],check=True)
        return raw.read_bytes()


def block(name, purpose, where, address, data):
    return Payload(Span(where,address,address+len(data),name),purpose,data)


def state_gate_assembly(decoder_origin):
    """Original preclassified extension entry, D3.W fighter ID, D0.W state.

    The native route remains outside this entry; an accidental native/system
    call returns an invalid sentinel rather than reaching extension data.
    """
    need(type(decoder_origin) is int and 0<=decoder_origin<0x100000 and decoder_origin%2==0,
         'invalid decoder origin')
    return f""".text
.globl _start
_start:
move.w %sr,-(%sp)
cmpi.w #{RESERVED_FIGHTER},%d3
bne.s invalid
move.w (%sp)+,%sr
jmp 0x{decoder_origin:x}
invalid:
moveq #-1,%d1
suba.l %a0,%a0
move.w (%sp)+,%sr
rts
"""


def collision_gate_assembly(collision_address):
    """Original separate extension attack route, D3.W fighter, D0.W attack.

    Return A0 pointer or zero; preserve SR and every other register. It does
    not patch any historical masked native readers or claim their reachability.
    """
    need(type(collision_address) is int and 0x200000<=collision_address and
         collision_address+ATTACKS_PER_GROUP*4<=0x300000 and collision_address%2==0,
         'invalid collision page')
    first=NATIVE_AND_SYSTEM_ATTACK_COUNT
    return f""".text
.globl _start
_start:
move.w %sr,-(%sp)
cmpi.w #{RESERVED_FIGHTER},%d3
bne.s invalid
cmpi.w #{first},%d0
bcs.s invalid
cmpi.w #{first+ATTACKS_PER_GROUP},%d0
bcc.s invalid
move.l %d0,-(%sp)
subi.w #{first},%d0
lsl.w #2,%d0
lea 0x{collision_address:x},%a0
movea.l (%a0,%d0.w),%a0
move.l (%sp)+,%d0
move.w (%sp)+,%sr
rts
invalid:
suba.l %a0,%a0
move.w (%sp)+,%sr
rts
"""


def collision_gate_block(combat, placement, *, binutils='m68k-linux-gnu-'):
    need(len(combat)==len(COMBAT_WINDOWS) and
         {b.selector for b in combat}==set(COMBAT_WINDOWS),'must supply exactly six combat bundles')
    need(len({b.collision_address for b in combat})==1,'collision page bases differ across banks')
    src=collision_gate_assembly(combat[0].collision_address)
    return block('collision-gate','combat','fixed',placement.collision_gate_origin,
                 assemble_decoder(src,binutils))


def compact_blocks(row, placement, *, binutils='m68k-linux-gnu-'):
    need(isinstance(placement,CompactPlacement),'missing compact placement')
    packed=encode(row)
    indexes=packed.index_pages()
    pages=packed.pages(placement.page_entries)
    src=decoder_assembly(len(packed.entries),packed.nibble,placement.page_entries,
                         placement.index_bases,placement.dictionary_bases)
    helper=assemble_decoder(src,binutils)
    gate_source=state_gate_assembly(placement.decoder_origin)
    state_gate=assemble_decoder(gate_source,binutils)
    blocks=tuple([block(f'index-{i}','state','fixed',a,d)
                  for i,(a,d) in enumerate(zip(placement.index_bases,indexes))]
                 +[block(f'dictionary-{i}','state','fixed',a,d)
                   for i,(a,d) in enumerate(zip(placement.dictionary_bases,pages))]
                 +[block('decoder','state','fixed',placement.decoder_origin,helper),
                   block('state-gate','state','fixed',placement.state_gate_origin,state_gate)])
    need(packed.decode()==row,'codec failed lossless check')
    return blocks, {'distinct_descriptors':len(packed.entries),'index_bits':4 if packed.nibble else 8,
                    'decoder_bytes':len(helper),'state_gate_bytes':len(state_gate),'state_gate_source_sha256':sha(gate_source.encode()),
                    'decoder_source_sha256':sha(src.encode()),
                    'packed_data_bytes':len(packed.indices)+4*len(packed.entries)}


@dataclass(frozen=True)
class CombatBundle:
    selector: int
    collision_address: int
    collision_pointers: tuple[int,...]
    collision_records: tuple[tuple[int,bytes],...]
    attack_addresses: tuple[int,...]
    attack_rows: tuple[bytes,...]

    def blocks(self):
        where=region(self.selector)
        need(where!='fixed','combat data must be banked')
        need(len(self.collision_pointers)==ATTACKS_PER_GROUP,'collision page needs every attack ID')
        # Every pointer must reference the beginning of a supplied complete
        # record in this bank; data semantics require a separate audit.
        records={}
        for address,data in self.collision_records:
            need(type(address) is int and address not in records,'duplicate collision record')
            rec=block(f'collision-record-{address:x}','combat',where,address,data)
            records[address]=rec
        need(all(type(p) is int and p in records for p in self.collision_pointers),
             'collision pointer not at an owned record entry')
        need(set(self.collision_pointers)==set(records),'unreferenced collision record')
        need(len(self.attack_addresses)==len(self.attack_rows)==len(DIRECTORIES),
             'missing or extra attack row')
        rows=[]
        for i,(address,data,directory) in enumerate(zip(self.attack_addresses,self.attack_rows,DIRECTORIES)):
            need(type(data) is bytes and len(data)==directory.row_size,'attack row size mismatch')
            rows.append(block(f'attack-row-{i}','combat',where,address,data))
        page=block('collision-page','combat',where,self.collision_address,
                   struct.pack('>'+str(ATTACKS_PER_GROUP)+'I',*self.collision_pointers))
        return (page,*rows,*records.values())


@dataclass(frozen=True)
class Package:
    payloads: tuple[Payload,...]
    report: dict


def prepare_package(*,row,placement,scripts,combat,atlas,physical_tiles,palette,
                    tile_reservations,sources,c32_sprites,grants,auxiliary=(),
                    resource_evidence=None,dispatch_evidence=None,binutils='m68k-linux-gnu-'):
    """Link the independently qualified components into one strict preflight.

    All region bytes are caller-supplied (CPU order for P-ROM windows).
    Sprite reservations additionally bind both standard and C32 source bytes.
    A valid output never proves actual ownership, script semantics or playable
    integration. No ROM file is modified.
    """
    need(isinstance(sources,Mapping),'expected source-region mapping')
    need(set(sources)<=set(REGIONS),'unknown source region')
    hashes={}
    for name,data in sources.items():
        lo,hi=REGIONS[name]
        need(type(data) is bytes and len(data)==hi-lo,f'source capacity mismatch: {name}')
        hashes[name]=sha(data)
    grants=tuple(grants)
    protected=known_protected_spans()
    for i,g in enumerate(grants):
        need(isinstance(g,Grant),'invalid grant record')
        need(hashes.get(g.span.region)==g.source_sha256,'grant source fingerprint mismatch')
        need(not any(overlaps(g.span,h.span) for h in grants[:i]),'overlapping ownership grants')
        need(not any(overlaps(g.span,s) for s in protected),'grant overlaps protected region')
    # Preserve the script-specific structural gate: every pointer, every
    # combat replica, complete owned entry, no extra unreferenced payload.
    script_grants=tuple(ScriptReservation(
        FIXED_WINDOW if g.span.region=='fixed' else int(g.span.region[4:]),
        g.span.start,g.span.end,g.source_sha256,g.evidence_sha256)
        for g in grants if g.purpose=='script')
    windows={FIXED_WINDOW:hashes['fixed']} if 'fixed' in hashes else {}
    windows.update({s:hashes[f'bank{s}'] for s in COMBAT_WINDOWS if f'bank{s}' in hashes})
    scripts=tuple(scripts)
    state_report=validate_state_contract(row,script_grants,scripts,windows,
         resource_evidence=resource_evidence,dispatch_evidence=dispatch_evidence)
    payloads,codec=compact_blocks(row,placement,binutils=binutils)
    payloads=list(payloads)
    payloads.extend(block(f'script-{s.address:x}','script',region(s.window),s.address,s.data)
                    for s in scripts)
    combat=tuple(combat)
    need(all(isinstance(b,CombatBundle) for b in combat),'invalid combat bundle')
    need(len(combat)==len(COMBAT_WINDOWS) and {b.selector for b in combat}==set(COMBAT_WINDOWS),
         'must supply exactly six combat bundles')
    for b in combat:
        payloads.extend(b.blocks())
    collision_gate=collision_gate_block(combat,placement,binutils=binutils)
    payloads.append(collision_gate)
    auxiliary=tuple(auxiliary)
    need(all(isinstance(p,Payload) and p.purpose in AUXILIARY for p in auxiliary),'invalid auxiliary payload')
    payloads.extend(auxiliary)
    # Integrate the optional lossless flip atlas with the existing physical
    # sprite ownership/zero-range validation, carrying flip bits separately.
    need(isinstance(atlas,FlipAtlas),'expected flip-aware atlas for original indexed frames')
    need(type(c32_sprites) is bytes and len(c32_sprites)==REGIONS['sprites'][1],
         'C32 source capacity mismatch')
    need('sprites' in sources,'missing standard sprite region')
    physical_tiles=tuple(physical_tiles)
    normalized=atlas.references(physical_tiles)
    wordmap=atlas.scb1_words(physical_tiles,palette)
    tile_payloads=tuple(TilePayload(i,data,sha(data)) for i,data in zip(physical_tiles,atlas.tiles))
    tile_reservations=tuple(tile_reservations)
    sprite_report=validate_sprite_contract(sources['sprites'],c32_sprites,tile_reservations,tile_payloads,
                {k:tuple(None if cell is None else cell[0] for cell in v) for k,v in normalized.items()})
    sprite_grants=tuple(Span('sprites',g.first*128,g.end*128,'sprite-grant')
                        for g in tile_reservations)
    payloads.extend(block(f'tile-{p.index:x}','sprites','sprites',p.index*128,p.data) for p in tile_payloads)
    # Cross-component overlap check, not just independent subsystem success.
    # A grant for one purpose cannot be borrowed by another.
    for p in payloads:
        if p.purpose=='sprites':
            continue
        need(any(g.purpose==p.purpose and g.span.region==p.span.region
                 and g.span.start<=p.span.start and p.span.end<=g.span.end for g in grants),
             f'no purpose-matched grant: {p.span.name}')
    validate_placement(tuple(p.span for p in payloads),
                       tuple(g.span for g in grants)+sprite_grants)
    sizes={}
    for p in payloads:
        sizes[p.span.region]=sizes.get(p.span.region,0)+len(p.data)
    reserved={}
    for gspan in (*tuple(g.span for g in grants),*sprite_grants):
        reserved[gspan.region]=reserved.get(gspan.region,0)+gspan.end-gspan.start
    missing_aux=tuple(name for name in AUXILIARY if not any(p.purpose==name for p in auxiliary))
    manifest=[]
    for p in payloads:
        if p.purpose=='sprites':
            owner=next(g for g in tile_reservations if g.first*128<=p.span.start and p.span.end<=g.end*128)
            evidence=owner.ownership_evidence_sha256
        else:
            owner=next(g for g in grants if g.purpose==p.purpose and g.span.region==p.span.region
                       and g.span.start<=p.span.start and p.span.end<=g.span.end)
            evidence=owner.evidence_sha256
        manifest.append({'region':p.span.region,'name':p.span.name,'purpose':p.purpose,
                         'start':p.span.start,'end_exclusive':p.span.end,'bytes':len(p.data),
                         'payload_sha256':sha(p.data),'source_sha256':hashes[p.span.region],
                         'ownership_evidence_sha256':evidence})
    report={'status':'STRUCTURAL_PREFLIGHT_ONLY','activation_allowed':False,'ownership_verified':False,
            'rom_written':False,'bytes_by_region':dict(sorted(sizes.items())),
            'total_payload_bytes':sum(sizes.values()),'payload_count':len(payloads),
            'reserved_bytes_by_region':dict(sorted(reserved.items())),
            'unused_reserved_bytes':sum(reserved.values())-sum(sizes.values()),
            'state_codec':codec,'script_payload_count':state_report.distinct_owned_payloads,
            'combat_selectors':list(COMBAT_WINDOWS),'collision_gate_bytes':len(collision_gate.data),'sprite_report':sprite_report,
            'sprite_reference_sha256':sha(repr(tuple(sorted(wordmap.items()))).encode()),
            'missing_auxiliary_payload_categories':missing_aux,
            # Presence is not semantic validation: opaque bytes never qualify
            # the category for activation.
            'unqualified_auxiliary_categories':AUXILIARY,
            'missing_resource_evidence':state_report.missing_resource_evidence,
            'missing_dispatch_evidence':state_report.missing_dispatch_evidence,
            'source_sha256':hashes,'c32_source_sha256':sha(c32_sprites),
            'payload_manifest':manifest}
    return Package(tuple(payloads),report)

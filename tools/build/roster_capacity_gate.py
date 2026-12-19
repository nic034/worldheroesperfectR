#!/usr/bin/env python3
"""Read-only capacity and placement checks. No ROM bytes are written.

Intervals are half-open. Candidate padding is never a grant. Reservation
ownership and payload completeness must be established independently; a
successful structural check alone must not enable an extension.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from attack_contract import COMBAT_WINDOWS, DIRECTORIES, PROTECTED_RANGES
from fighter_contract import CLASS_ROW_SIZE, POINTER_ROW_SIZE
from roster_allocation_audit import FIXED_EXCLUSIONS, BANK_EXCLUSIONS, subtract_intervals

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / 'docs/evidence'
MIB = 1 << 20
TILE_BYTES = 128
C32_END = 32 * MIB
HELPER_BYTES = 142  # measured extension-only synthetic helper, not a production hook
FIXED_MINIMUM = (CLASS_ROW_SIZE, *(POINTER_ROW_SIZE // 3 for _ in range(3)), HELPER_BYTES)
BANK_MINIMUM = (512, *(d.row_size for d in DIRECTORIES))
REGIONS = {'fixed': (0, MIB), **{f'bank{n}': (0x200000, 0x300000) for n in COMBAT_WINDOWS},
           'sprites': (0, C32_END), 'fix': (0, 0x20000), 'm1': (0, 0x40000),
           'samples': (0, 8 * MIB)}
ALIGNMENT = {r: 2 for r in REGIONS}
ALIGNMENT.update(sprites=TILE_BYTES, fix=32, m1=1, samples=1)


@dataclass(frozen=True)
class Span:
    region: str
    start: int
    end: int
    name: str


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def valid_span(s):
    require(s.region in REGIONS, f'unknown region: {s.region}')
    require(isinstance(s.name, str) and s.name.strip(), 'unnamed reservation')
    lo, hi = REGIONS[s.region]
    align = ALIGNMENT[s.region]
    require(type(s.start) is int and type(s.end) is int and
            lo <= s.start < s.end <= hi, f'out of range: {s.name}')
    require(s.start % align == s.end % align == 0, f'unaligned: {s.name}')


def overlaps(a, b):
    return a.region == b.region and a.start < b.end and b.start < a.end


def physical_program_span(s):
    """Map CPU address intervals to the compact 8 MiB program file geometry."""
    valid_span(s)
    if s.region == 'fixed':
        return s.start, s.end
    require(s.region.startswith('bank'), 'not a program region')
    selector = int(s.region[4:])
    offset = (selector + 1) * MIB - 0x200000
    return s.start + offset, s.end + offset


def validate_placement(blocks, owned, protected=()):
    """Validate blocks against independently audited grants, not padding.

    'owned' must come from an external ownership audit for the identical
    inputs. This function checks geometry, not the truth of that audit.
    """
    blocks, owned = tuple(blocks), tuple(owned)
    protected = (*known_protected_spans(), *protected)
    require(blocks and owned, 'no complete placement or audited grants')
    for s in (*blocks, *owned, *protected):
        valid_span(s)
    require(len({(s.region, s.name) for s in blocks}) == len(blocks),
            'duplicate block name in one region')
    for i, block in enumerate(blocks):
        require(not any(overlaps(block, other) for other in blocks[:i]),
                f'overlapping blocks: {block.name}')
        require(not any(overlaps(block, other) for other in protected),
                f'protected region: {block.name}')
        require(any(g.region == block.region and g.start <= block.start
                    and block.end <= g.end for g in owned),
                f'no single audited grant contains: {block.name}')
    # Combat-bank data is replicated at the same CPU-relative address.
    # An omitted bank, or accidentally placing two rows differently, fails.
    banks = {f'bank{n}' for n in COMBAT_WINDOWS}
    grouped = {}
    for block in blocks:
        if block.region in banks:
            grouped.setdefault(block.name, []).append(block)
    for name, rows in grouped.items():
        require({r.region for r in rows} == banks and
                len({(r.start, r.end) for r in rows}) == 1,
                f'inconsistent combat-bank replicas: {name}')
    return True


def can_pack(sizes, capacities):
    """Exact finite bin packing for the small indivisible rows in this audit."""
    require(all(type(x) is int and x > 0 for x in (*sizes, *capacities)),
            'invalid size or capacity')
    sizes = tuple(sorted(sizes, reverse=True))
    from functools import lru_cache

    @lru_cache(None)
    def search(index, bins):
        if index == len(sizes):
            return True
        size = sizes[index]
        if not bins or size > bins[0] or sum(sizes[index:]) > sum(bins):
            return False
        for i, available in enumerate(bins):
            if available < size:
                break
            if i and available == bins[i - 1]:
                continue
            remaining = list(bins)
            remaining[i] -= size
            if search(index + 1, tuple(sorted(remaining, reverse=True))):
                return True
        return False

    return search(0, tuple(sorted(capacities, reverse=True)))


def catalog_layout(path):
    """Audit the software-list load geometry, including odd/even C-ROM lanes.

    Supports exactly the flags used by these two catalogs. Any other flag
    fails closed rather than pretending it is a linear load.
    """
    raw = Path(path).read_bytes()
    root = ET.fromstring(raw)
    entries = root.findall("./software[@name='whpdm']/part[@interface='neo_cart']")
    require(len(entries) == 1, 'expected exactly one target cart')
    regions = {}
    for area in entries[0].findall('dataarea'):
        name, size = area.attrib['name'], int(area.attrib['size'], 0)
        require(name not in regions and size > 0, 'invalid/duplicate dataarea')
        lanes = [[], []]
        previous = None
        for rom in area.findall('rom'):
            flag = rom.get('loadflag', '')
            start, length = (int(rom.attrib[k], 0) for k in ('offset', 'size'))
            require(start >= 0 and length > 0, 'invalid ROM load interval')
            if flag == 'continue':
                require(previous is not None, 'continue without prior load')
                stride, swap = previous
            else:
                require(flag in ('', 'load16_word_swap', 'load16_byte'), 'unsupported load flag')
                stride, swap = (2 if flag == 'load16_byte' else 1), flag == 'load16_word_swap'
                previous = stride, swap
            require(not swap or (start % 2 == length % 2 == 0), 'unaligned word load')
            end = start + stride * (length - 1) + 1
            require(end <= size, f'{name}: ROM load exceeds region')
            # Convert mapped bytes to two independent contiguous lane intervals.
            for parity in range(2):
                if stride == 2 and parity != start % 2:
                    continue
                lo = (start + ((parity - start) % 2)) // 2
                hi = (end + ((parity - end) % 2)) // 2
                if lo < hi:
                    require(not any(lo < b and a < hi for a, b in lanes[parity]),
                            f'{name}: overlapping mapped bytes')
                    lanes[parity].append((lo, hi))
        mapped = sum(b-a for lane in lanes for a,b in lane)
        require(mapped > 0, f'{name}: no ROM data')
        regions[name] = {'region_bytes': size, 'mapped_bytes': mapped,
                         'unmapped_bytes': size - mapped}
    require(set(regions) == {'maincpu','fixed','audiocpu','ymsnd:adpcma','sprites'},
            'unexpected ROM regions')
    return {'sha256': hashlib.sha256(raw).hexdigest(), 'regions': regions}


def load_evidence(stem):
    return json.loads((EVIDENCE / f'roster-id20-{stem}-2026-12-17.json').read_text())


def pair(item, start='start'):
    return int(item[start], 16), int(item['end_exclusive'], 16)


def known_protected_spans():
    """Conservative known exclusions; this is deliberately not a full map."""
    fixed = [Span('fixed', a,b,reason) for a,b,reason in FIXED_EXCLUSIONS]
    tail = load_evidence('fixed-tail')
    fixed += [Span('fixed', *pair(t['table']), 'live indexed table')
              for t in tail['decoded_indexed_tables']]
    fixed.append(Span('fixed', *pair(tail['unresolved_padding']), 'unresolved padding'))
    bank = [Span(f'bank{n}',a,b,'known bank exclusion') for n in COMBAT_WINDOWS
            for a,b in (*PROTECTED_RANGES, *((a,b) for a,b,_ in BANK_EXCLUSIONS))]
    c32 = [Span('sprites', a*TILE_BYTES,b*TILE_BYTES,'C32 reservation')
           for a,b in (pair(r,'first') for r in load_evidence('sprite-space')['excluded_c32_intervals'])]
    return fixed + bank + c32


def screening(current_xml, alternate_xml=None):
    alloc, tail, collision, sprite = map(load_evidence,
        ('allocation', 'fixed-tail', 'collision-dispatch', 'sprite-space'))
    require(all(alloc[k] == tail[k] for k in ('p1_sha256','p2_sha256')),
            'evidence program fingerprints disagree')
    fixed = alloc['fixed_after_exclusions']
    # Drop every previously tempting class-sized run that intersects a live
    # table or the unresolved run, rather than freeing the unused-looking tail.
    blocked = [pair(t['table']) for t in tail['decoded_indexed_tables']]
    blocked.append(pair(tail['unresolved_padding']))
    runs = [pair(r) for r in fixed['largest_candidate_intervals']]
    remaining = [(a,b) for a,b in runs if not any(a<d and c<b for c,d in blocked)]
    bank_runs = [pair(r) for r in collision['common_page_screen']['page_sized_run_intervals']]
    bank_runs = subtract_intervals(bank_runs, [*PROTECTED_RANGES,
                                               *((a,b) for a,b,_ in BANK_EXCLUSIONS)])
    # Tiles are counted in units of 128 bytes, not linear ROM gaps.
    tile_runs = [pair(r, 'first') for r in sprite['candidate_ranges']]
    exclusions = [pair(r, 'first') for r in sprite['excluded_c32_intervals']]
    require(all(0 <= a < b <= C32_END // TILE_BYTES for a,b in tile_runs),
            'candidate exceeds C32')
    require(all(not (a<d and c<b) for a,b in tile_runs for c,d in exclusions),
            'candidate intersects C32 reservation')
    require(all(b<=c for (_,b),(c,_) in zip(sorted(tile_runs),sorted(tile_runs)[1:])),
            'overlapping tile runs')
    require(sum(b-a for a,b in tile_runs)==sprite['candidate_zero_tiles_outside_reservations'],
            'sprite candidate total mismatch')
    current = catalog_layout(current_xml)
    expected = {'maincpu': 8*MIB,'fixed': 0x20000,'audiocpu': 0x40000,
                'ymsnd:adpcma': 8*MIB,'sprites': 64*MIB}
    require(all(current['regions'][k]['region_bytes'] == n and
                current['regions'][k]['mapped_bytes'] == n for k,n in expected.items()),
            'current catalog no longer matches compact release geometry')
    report = {
        'status': 'BLOCKED_UNPROVEN_OWNERSHIP_AND_PAYLOADS',
        'activation_allowed': False, 'rom_written': False,
        'program_sha256': {k: alloc[k] for k in ('p1_sha256','p2_sha256')},
        'current_catalog': current,
        'fixed': {'known_minimum_bytes': sum(FIXED_MINIMUM), 'indivisible_blocks': FIXED_MINIMUM,
                  'largest_reported_candidate_after_new_exclusions': max((b-a for a,b in remaining),default=0),
                  'reported_candidate_runs_after_new_exclusions': len(remaining),
                  'pack_in_reported_subset': can_pack(FIXED_MINIMUM, [b-a for a,b in remaining]),
                  'all_reported_class_sized_runs_blocked': all(
                      any(a<d and c<b for c,d in blocked)
                      for a,b in (pair(r) for r in alloc['fixed_class_sized_address_pattern_screen'])),
                  'confirmed_owned_bytes': 0},
        'combat_banks': {'selectors': COMBAT_WINDOWS, 'known_minimum_per_window_bytes': sum(BANK_MINIMUM),
                         'minimum_all_windows_bytes': sum(BANK_MINIMUM)*len(COMBAT_WINDOWS),
                         'indivisible_blocks': BANK_MINIMUM,
                         'screened_common_runs': len(bank_runs),
                         'pack_in_reported_subset': can_pack(BANK_MINIMUM,[b-a for a,b in bank_runs]),
                         'confirmed_owned_bytes': 0},
        'sprites_c32': {'limit_bytes': C32_END, 'tile_bytes': TILE_BYTES,
                        'candidate_tiles': sum(b-a for a,b in tile_runs),
                        'candidate_bytes': sum(b-a for a,b in tile_runs)*TILE_BYTES,
                        'largest_candidate_bytes': max(b-a for a,b in tile_runs)*TILE_BYTES,
                        'confirmed_owned_bytes': 0},
        'excluded_from_minimum': ['script bodies','collision records','animation and sprite payloads',
                                  'portraits and palettes','AI and input','audio','additional hooks and dispatch',
                                  'auxiliary row ownership and payloads'],
        'limitations': ['Historical padding subset is not a full allocation map.',
                        'A feasible packing of uniform bytes is not ownership.',
                        'The helper minimum is from a synthetic bench, not production code.',
                        'Catalog geometry is not ROM content verification or gameplay qualification.']
    }
    if alternate_xml is not None:
        alt = catalog_layout(alternate_xml)
        report['alternate_catalog'] = alt
        report['alternate_matches_current_geometry'] = alt['regions'] == current['regions']
        report['alternate_identical_to_current'] = alt['sha256'] == current['sha256']
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--current-xml', type=Path, default=ROOT/'patches/neogeo.xml')
    parser.add_argument('--alternate-xml', type=Path)
    args = parser.parse_args()
    print(json.dumps(screening(args.current_xml,args.alternate_xml), indent=2))

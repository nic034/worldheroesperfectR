#!/usr/bin/env python3
"""Read-only attack-layout audit and dormant future-fighter reservation contract.

The released attack directories contain group slots 0..31, but groups 20..31
alias the system group. They are *not* demonstrated unused. The separate flat
collision directory ends at attack 0x9ff. The routines below neither allocate
space automatically nor emit/modify ROMs, and cannot authorize activation.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import struct
from typing import Mapping, Optional, Sequence
from zipfile import ZipFile

from fighter_contract import COMBAT_WINDOWS
from preview_rom import P1, P2, word_swap
from roster_integration_audit import RELEASE_PROGRAM

BANK_START = 0x200000
BANK_END = 0x300000
BANK_SIZE = BANK_END - BANK_START
ATTACKS_PER_GROUP = 0x80
GROUP_COUNT = 32
NATIVE_GROUP_COUNT = 19
SYSTEM_GROUP = 19
SYSTEM_ATTACK_IDS = tuple(range(0x980, 0xA00))
NATIVE_AND_SYSTEM_ATTACK_COUNT = 20 * ATTACKS_PER_GROUP
TRAP_IDS = (0x990, 0x991, 0x992, 0x993)
COLLISION_SITE = 0x200074
COLLISION_BASE = 0x22ED8A
COLLISION_POINTER_END = 0x23158A
ATTACK_DIRECTORY_BASE = 0x2361DC
ATTACK_ROWS_BASE = 0x2366DC
ATTACK_ROWS_END = 0x2415DC
ATTACK_ROW_BYTES = 0x8C0


@dataclass(frozen=True)
class AttackDirectory:
    site: int
    directory: int
    first_row_offset: int
    row_size: int
    trap_record_width: Optional[int] = None


# Row lengths are derived from adjacent row starts and the 0x8c0 stride.
# C4 has only 64 bytes: its indexing/packing has not been interpreted. Only
# the previously verified reaction/ground/air/damage directories have a
# known two-byte trap subrecord semantics.
DIRECTORIES = (
    AttackDirectory(0x2000A0, 0x2361DC, 0x000, 0x100, 2),
    AttackDirectory(0x2000A4, 0x23625C, 0x100, 0x100),
    AttackDirectory(0x2000A8, 0x2362DC, 0x200, 0x100, 2),
    AttackDirectory(0x2000AC, 0x23635C, 0x300, 0x100, 2),
    AttackDirectory(0x2000B0, 0x2363DC, 0x400, 0x100),
    AttackDirectory(0x2000B4, 0x2364DC, 0x600, 0x100),
    AttackDirectory(0x2000B8, 0x23655C, 0x700, 0x100),
    AttackDirectory(0x2000BC, 0x23645C, 0x500, 0x100, 2),
    AttackDirectory(0x2000C0, 0x2365DC, 0x800, 0x080),
    AttackDirectory(0x2000C4, 0x23665C, 0x880, 0x040),
)
DIRECTORY_BY_SITE = {d.site: d for d in DIRECTORIES}
# This is a conservative known protected region, not a complete bank map.
# Anything *outside* it still requires independently proven ownership.
PROTECTED_RANGES = ((BANK_START, 0x200204), (COLLISION_BASE, ATTACK_ROWS_END))
REQUIRED_EVIDENCE = (
    "all_attack_id_producers_and_consumers",
    "candidate_group_unreachable_in_native_and_system_combat",
    "preserve_native_collision_pointer_prefix",
    "new_collision_record_ownership_and_format",
    "new_attack_row_payloads_and_format",
    "attack_and_collision_dispatch_with_no_native_timing_regression",
    "all_combat_windows_and_death_match_traps",
)


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _digest(value, description):
    _require(isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None,
             f"{description} must be a lowercase SHA-256 digest")


def _bank_read(bank, start, size):
    _require(type(start) is int and type(size) is int and start % 2 == 0
             and size > 0 and BANK_START <= start < start + size <= BANK_END,
             f"invalid bank interval: {start!r}, {size!r}")
    return bank[start - BANK_START:start - BANK_START + size]


def _pointer(bank, address):
    return struct.unpack(">I", _bank_read(bank, address, 4))[0]


def _windows(windows):
    _require(isinstance(windows, Mapping)
             and all(type(selector) is int for selector in windows)
             and set(windows) == set(COMBAT_WINDOWS), "exactly six combat windows required")
    for selector, bank in windows.items():
        _require(isinstance(bank, bytes) and len(bank) == BANK_SIZE,
                 f"selector {selector}: expected immutable 1 MiB CPU-order window")


def load_combat_windows(source: Path):
    """Load exact current release locally; no program content is emitted."""
    with ZipFile(source / "whpdm.zip") as archive:
        p1, p2 = (archive.read(name) for name in (P1, P2))
    _require(tuple(hashlib.sha1(data).hexdigest() for data in (p1, p2)) == RELEASE_PROGRAM,
             "unsupported program pair; re-audit attack geometry before extending")
    _require(len(p1) == 2 * BANK_SIZE and len(p2) == 6 * BANK_SIZE,
             "unexpected compact program layout")
    p1, p2 = bytes(word_swap(p1)), bytes(word_swap(p2))
    return {selector: p1[BANK_SIZE:] if selector == 0
            else p2[(selector - 1) * BANK_SIZE:selector * BANK_SIZE]
            for selector in COMBAT_WINDOWS}


def audit_attack_layout(windows):
    """Audit the ten directories and all 2,560 existing collision pointers.

    Exact directory pointer geometry is checked, not assumed from padding.
    The minimum collision pointer coincides with the end of the pointer array:
    extending it in place would overwrite collision records.
    """
    _windows(windows)
    result = []
    for selector in COMBAT_WINDOWS:
        bank = windows[selector]
        collision = _pointer(bank, COLLISION_SITE)
        _require(collision == COLLISION_BASE, f"selector {selector}: unexpected collision directory")
        collision_raw = _bank_read(bank, collision, NATIVE_AND_SYSTEM_ATTACK_COUNT * 4)
        pointers = struct.unpack(f">{NATIVE_AND_SYSTEM_ATTACK_COUNT}I", collision_raw)
        _require(collision + len(collision_raw) == COLLISION_POINTER_END
                 and min(pointers) == COLLISION_POINTER_END
                 and all(v % 2 == 0 and COLLISION_POINTER_END <= v < ATTACK_DIRECTORY_BASE
                         for v in pointers), f"selector {selector}: unexpected collision pointer geometry")
        directories = []
        for spec in DIRECTORIES:
            directory = _pointer(bank, spec.site)
            _require(directory == spec.directory,
                     f"selector {selector}: unknown attack directory at {spec.site:#x}")
            raw = _bank_read(bank, directory, GROUP_COUNT * 4)
            slots = struct.unpack(f">{GROUP_COUNT}I", raw)
            expected = tuple(ATTACK_ROWS_BASE + min(group, SYSTEM_GROUP) * ATTACK_ROW_BYTES
                             + spec.first_row_offset for group in range(GROUP_COUNT))
            _require(slots == expected,
                     f"selector {selector}: unexpected group pointer at {spec.site:#x}")
            system_ptr = slots[SYSTEM_GROUP]
            system_row = _bank_read(bank, system_ptr, spec.row_size)
            trap_digest = None
            if spec.trap_record_width is not None:
                width = spec.trap_record_width
                trap_digest = _sha(b"".join(system_row[(attack & 0x7f) * width:
                                                       (attack & 0x7f) * width + width]
                                            for attack in TRAP_IDS))
            native_raw = b"".join(_bank_read(bank, ptr, spec.row_size)
                                  for ptr in slots[:SYSTEM_GROUP])
            directories.append({
                "header_site": hex(spec.site), "directory": hex(directory),
                "trap_record_width": spec.trap_record_width, "row_size": spec.row_size,
                "system_row": hex(system_ptr), "aliased_groups": list(range(SYSTEM_GROUP + 1, GROUP_COUNT)),
                "pointer_table_sha256": _sha(raw),
                "native_rows_sha256": _sha(native_raw),
                "system_row_sha256": _sha(system_row), "trap_records_sha256": trap_digest,
            })
        result.append({
            "selector": selector, "source_window_sha256": _sha(bank),
            "collision": {"header_site": hex(COLLISION_SITE), "directory": hex(collision),
                          "entries": len(pointers), "end_exclusive": hex(COLLISION_POINTER_END),
                          "first_record": hex(min(pointers)), "distinct_records": len(set(pointers)),
                          "pointer_prefix_sha256": _sha(collision_raw),
                          "in_place_extension_allowed": False},
            "attack_directories": directories,
        })
    # In a supported image the trap records of the Death Match banks differ
    # from the native normal bank. Lack of this expected difference is a
    # rejection, rather than treating an incomplete bank copy as valid.
    normal = result[0]["attack_directories"]
    for entry in result[1:]:
        _require(any(a["trap_records_sha256"] is not None
                     and a["trap_records_sha256"] != b["trap_records_sha256"]
                     for a, b in zip(normal, entry["attack_directories"])),
                 f"selector {entry['selector']}: expected Death Match trap data absent")
    return {
        "status": "GEOMETRY_ONLY", "selectable": False, "native_groups": NATIVE_GROUP_COUNT,
        "system_group": SYSTEM_GROUP, "trap_ids": [hex(x) for x in TRAP_IDS],
        "directory_slots": GROUP_COUNT, "attack_entries_per_group": ATTACKS_PER_GROUP,
        "attack_rows_bytes_per_group": ATTACK_ROW_BYTES,
        "candidate_groups_not_proven_unused": list(range(SYSTEM_GROUP + 1, GROUP_COUNT)),
        "collision_entries": NATIVE_AND_SYSTEM_ATTACK_COUNT,
        "combat_windows": result, "rom_written": False, "activation_allowed": False,
    }


def _candidate_group(group):
    _require(type(group) is int and SYSTEM_GROUP < group < GROUP_COUNT,
             "candidate must be a separate group 20..31; groups 0..18 are native and 19 is system/traps")


def reservation_sizes(group):
    """Return exact proposed region sizes, including full collision relocation.

    Groups higher than 20 require collision slots for every intervening attack
    ID. The contents and safety of those intervening records remain unproved.
    """
    _candidate_group(group)
    return {**{spec.site: spec.row_size for spec in DIRECTORIES},
            COLLISION_SITE: (group + 1) * ATTACKS_PER_GROUP * 4}


@dataclass(frozen=True)
class AttackRegionReservation:
    selector: int
    header_site: int
    start: int
    end: int
    source_window_sha256: str
    preimage_sha256: str
    allocation_evidence_sha256: str

    def __post_init__(self):
        _require(type(self.selector) is int and self.selector in COMBAT_WINDOWS,
                 "invalid combat selector")
        _require(type(self.header_site) is int and
                 self.header_site in (*DIRECTORY_BY_SITE, COLLISION_SITE), "unknown attack table")
        _require(type(self.start) is int and type(self.end) is int and
                 self.start % 2 == 0 and self.end % 2 == 0 and
                 BANK_START <= self.start < self.end <= BANK_END,
                 "invalid word-aligned reservation")
        for low, high in PROTECTED_RANGES:
            _require(not (self.start < high and low < self.end),
                     "reservation overlaps existing header, collision or attack data")
        for value, description in (
            (self.source_window_sha256, "source window"), (self.preimage_sha256, "region preimage"),
            (self.allocation_evidence_sha256, "independent allocation audit"),
        ):
            _digest(value, description)


def validate_attack_reservations(group, windows, reservations: Sequence[AttackRegionReservation],
                                 evidence: Mapping[str, str]):
    """Validate a dormant relocation plan against actual source bytes.

    A complete submission reserves ten independent new attack rows plus one
    relocated collision pointer directory for every combat window. Only one
    candidate slot per attack directory could be retargeted later; the original
    native/system collision pointer prefix would have to remain byte-identical.
    No pointer, byte or register is changed by this function.

    Evidence digests identify caller-supplied independent reports. Their
    contents are not checked here; completeness and matching source/preimage
    fingerprints are necessary but not sufficient evidence of free space,
    attack-ID reachability, actual payload/collision data, or safe dispatch.
    Even when all references are supplied, activation remains prohibited.
    """
    sizes = reservation_sizes(group)
    baseline = audit_attack_layout(windows)
    _require(isinstance(evidence, Mapping) and set(evidence) == set(REQUIRED_EVIDENCE),
             "complete independent attack/dispatch/ownership evidence references required")
    for key in REQUIRED_EVIDENCE:
        _digest(evidence[key], key)
    expected = {(selector, site) for selector in COMBAT_WINDOWS for site in sizes}
    seen = set()
    ranges = {selector: [] for selector in COMBAT_WINDOWS}
    bank_hashes = {entry["selector"]: entry["source_window_sha256"]
                   for entry in baseline["combat_windows"]}
    plan = []
    for region in reservations:
        _require(isinstance(region, AttackRegionReservation), "expected explicit attack reservations")
        key = region.selector, region.header_site
        _require(key not in seen and key in expected, f"duplicate or unknown reservation: {key}")
        _require(region.end - region.start == sizes[region.header_site],
                 f"incorrect reservation size for {key}")
        _require(region.source_window_sha256 == bank_hashes[region.selector],
                 f"source window SHA-256 mismatch for {key}")
        bank = windows[region.selector]
        _require(_sha(_bank_read(bank, region.start, region.end - region.start)) == region.preimage_sha256,
                 f"source preimage SHA-256 mismatch for {key}")
        ranges[region.selector].append((region.start, region.end))
        site = region.header_site
        # The collision header is the only full-table pointer that would
        # change. Attack directories retain their bases and all other slots.
        pointer_site = site if site == COLLISION_SITE else DIRECTORY_BY_SITE[site].directory + group * 4
        plan.append({"selector": region.selector, "header_site": hex(site),
                     "prospective_pointer_site": hex(pointer_site),
                     "prospective_target": hex(region.start), "end_exclusive": hex(region.end)})
        seen.add(key)
    _require(seen == expected, "complete six-window attack and collision reservation coverage required")
    for selector, intervals in ranges.items():
        intervals.sort()
        _require(all(end <= start for (_, end), (start, _) in zip(intervals, intervals[1:])),
                 f"overlapping reservations in selector {selector}")
    return {
        "status": "STRUCTURAL_RESERVATIONS_ONLY", "candidate_group": group,
        "proposed_attack_id_range": [hex(group * ATTACKS_PER_GROUP), hex((group + 1) * ATTACKS_PER_GROUP - 1)],
        "attack_rows_bytes_per_window": ATTACK_ROW_BYTES,
        "relocated_collision_entries": (group + 1) * ATTACKS_PER_GROUP,
        "relocated_collision_bytes_per_window": sizes[COLLISION_SITE],
        "preserve_existing_collision_entries": NATIVE_AND_SYSTEM_ATTACK_COUNT,
        "preserve_existing_collision_prefix_sha256": {
            str(entry["selector"]): entry["collision"]["pointer_prefix_sha256"]
            for entry in baseline["combat_windows"]},
        "reserved_regions": len(seen), "prospective_pointer_updates": plan,
        "independent_evidence_referenced_not_verified": True,
        "actual_payloads_and_dispatch_qualified": False, "activation_allowed": False, "rom_written": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Patcher OUT folder")
    parser.add_argument("--report", type=Path, help="write new geometry JSON (never overwrite)")
    args = parser.parse_args()
    report = json.dumps(audit_attack_layout(load_combat_windows(args.source)), indent=2) + "\n"
    if args.report:
        with args.report.open("x", encoding="utf-8") as out:
            out.write(report)
    else:
        print(report, end="")


if __name__ == "__main__":
    main()

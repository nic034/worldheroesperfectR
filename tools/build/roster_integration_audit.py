#!/usr/bin/env python3
"""Read-only integration preflight for an additional, still-disabled fighter.

Run against the OUT folder rebuilt from the released IPS kit.  Never emits
game ROMs or changes a selection table on disk.  The report is intentionally
limited to addresses, counts and fingerprints, not fighter assets.
"""

import argparse
import hashlib
import json
import struct
from pathlib import Path
from zipfile import ZipFile

import roster
from preview_rom import P1, P2, word_swap

HISTORICAL_RELEASE_PROGRAM = ("7254d41c9351beabc21aaf56396b4f44b29f0cd3",
                              "6d4a61d23c5e6cbf96e8b9f2c03fca9815d2a4ff")
RELEASE_PROGRAM = ("c883ff8a8e0a0e1b09b658ebcc1339e668376731",
                   "d242ef038acb29d8e8612ccccdeb686529bf95e2")
SELECTOR_ORIGIN = 0x2ED40  # existing, documented developer preview reservation
WINDOW = 0x100000
COMBAT_SELECTORS = (0, 2, 3, 4, 5, 6)
SYSTEM_ATTACK_GROUP = 19
SYSTEM_ATTACK_BASE = 0x980
TRAP_ATTACKS = (0x990, 0x991, 0x992, 0x993)

# The eight native readers do not all receive an index in the same unit.
# In particular two script readers already receive a byte offset; the other
# four scale a state index *after* loading the pointer-table base.  Check the
# surrounding instructions before designing a common out-of-line lookup.
# Only short instruction contexts, not game data, are recorded here.
READERS = (
    (0x153BA, "class", 1, "A1", "2f00", "d2c0700010110240003fe548"),
    (0x1548E, "class", 1, "A1", "2f00", "d2c0700010110240003fe548"),
    (0x153DA, "script", 4, "A0", "201fd080d080", "d1c02b5060d0"),
    (0x154AE, "script", 4, "A0", "201fd080d080", "d1c02b5160f4"),
    (0x160A6, "script", 1, "A0", "302c60da02800000ffff122c60dc", "43faf4a4e548d1c02050"),
    (0x1614E, "script", 1, "A0", "302c60da02800000ffff122c60dc", "43faf3fce548d1c02050"),
    (0x16202, "script", 1, "A0", "38802941000443faf352", "d080d080d1c02050"),
    (0x16310, "script", 1, "A0", "388043faf244", "d080d080d1c02050"),
)

# Pointers to the reaction, ground-state, air-state and damage tables.
# Group 19 is used by the engine's Death Match trap bridge.  The four trap
# sub-indices 0x10..0x13 each occupy two bytes in these rows.
ATTACK_TABLES = (("reaction", 0x2000A0), ("ground", 0x2000A8),
                 ("air", 0x2000AC), ("damage", 0x2000BC))


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact(data, offset, size, label):
    require(0 <= offset and offset + size <= len(data), f"Truncated {label}")
    return data[offset:offset + size]


def read_u32(data, offset, label):
    return struct.unpack(">I", exact(data, offset, 4, label))[0]


def audit_readers(program):
    fixed, banked = roster.audit_fighter_state_tables(program)
    checks = []
    for site, kind, scale, reg, prefix_hex, suffix_hex in READERS:
        prefix, suffix = bytes.fromhex(prefix_hex), bytes.fromhex(suffix_hex)
        require(exact(program, site - len(prefix), len(prefix), "reader prefix") == prefix,
                f"Unknown D0 setup before {site:#x}")
        require(exact(program, site + 6, len(suffix), "reader continuation") == suffix,
                f"Unknown reader continuation at {site:#x}")
        checks.append({"site": hex(site), "table": kind,
                       "index_register": "D0", "index_unit_bytes": scale,
                       "loaded_base_register": reg,
                       "id20_first_index_in_reader_units": roster.NATIVE_STATES * scale,
                       "id20_end_exclusive_in_reader_units":
                           (roster.NATIVE_STATES + roster.STATES_PER_FIGHTER) * scale})
    return {"native_states": roster.NATIVE_STATES,
            "native_fixed_script_pointers": fixed, "native_banked_script_pointers": banked,
            "class_table_end_exclusive": hex(roster.CLASS_TABLE + roster.NATIVE_STATES),
            "script_table_end_exclusive": hex(roster.SCRIPT_TABLE + roster.NATIVE_STATES * 4),
            "readers": checks}


def audit_selector(program):
    # This is the existing preview reservation, not a new unproved code cave.
    # The temporary in-memory result must keep all native entries and must not
    # expose ID20.  No bytes from it are written to a ROM file.
    relocated = roster.relocate_selector_tables(program, SELECTOR_ORIGIN)
    new_rows = struct.unpack_from(">4I", relocated, SELECTOR_ORIGIN)
    for old, new in zip(roster.SELECTOR_DIRECTIONS, new_rows):
        require(relocated[new:new + 20] == program[old:old + 20], "Native cursor route changed")
        require(20 not in relocated[new:new + 20], "ID20 unexpectedly reachable by cursor")
        require(relocated[new + 20] == 0, "ID20 direction row was not disabled")
    positions = SELECTOR_ORIGIN + 100
    require(relocated[positions:positions + 80] == program[roster.SELECTOR_POSITIONS:roster.SELECTOR_POSITIONS + 80],
            "Native cursor position changed")
    require(relocated[positions + 80:positions + 84] == bytes(4), "ID20 position is not zero")
    changed = [i for i, (old, new) in enumerate(zip(program, relocated)) if old != new]
    allowed = set(range(SELECTOR_ORIGIN, SELECTOR_ORIGIN + roster.SELECTOR_RESERVATION_SIZE)) | set(range(0x1E318, 0x1E332))
    require(len(program) == len(relocated) and set(changed) <= allowed, "Unexpected selector preview write")
    return {"origin": hex(SELECTOR_ORIGIN), "reservation_bytes": roster.SELECTOR_RESERVATION_SIZE,
            "native_direction_entries_preserved": 80, "native_position_entries_preserved": 20,
            "preview_changed_bytes": len(changed), "id20_reachable_via_cursor": False,
            "rom_written": False}


def bank_read(bank, cpu_address, size, label):
    require(cpu_address % 2 == 0 and 0x200000 <= cpu_address < 0x300000,
            f"Invalid bank address for {label}: {cpu_address:#x}")
    offset = cpu_address - 0x200000
    return exact(bank, offset, size, label)


def bank_long(bank, cpu_address, label):
    return struct.unpack(">I", bank_read(bank, cpu_address, 4, label))[0]


def audit_system_attack_group(p1, p2):
    require(len(p1) == 2 * WINDOW and len(p2) == 6 * WINDOW, "Unexpected compact program layout")
    result = []
    for selector in COMBAT_SELECTORS:
        bank = p1[WINDOW:] if selector == 0 else p2[(selector - 1) * WINDOW:selector * WINDOW]
        rows = {}
        for label, pointer_site in ATTACK_TABLES:
            table = bank_long(bank, pointer_site, label + " table pointer")
            group = bank_long(bank, table + SYSTEM_ATTACK_GROUP * 4, label + " group 19 pointer")
            subrange = bank_read(bank, group + 0x10 * 2, 4 * 2, label + " trap records")
            rows[label] = {"table": hex(table), "group19": hex(group), "trap_records_sha256": sha256(subrange)}
        result.append({"selector": selector, "tables": rows})
    normal = result[0]["tables"]
    for entry in result[1:]:
        require(any(entry["tables"][key]["trap_records_sha256"] != normal[key]["trap_records_sha256"]
                    for key in normal), f"Expected DM trap allocation absent in selector {entry['selector']}")
    return {"reserved_group": SYSTEM_ATTACK_GROUP, "reserved_base": hex(SYSTEM_ATTACK_BASE),
            "trap_attack_ids": [hex(attack) for attack in TRAP_ATTACKS],
            "automatic_group_for_id20_allowed": False, "combat_windows": result}


def audit(source):
    with ZipFile(source / "whpdm.zip") as rom:
        p1, p2 = rom.read(P1), rom.read(P2)
    fingerprints = tuple(hashlib.sha1(data).hexdigest() for data in (p1, p2))
    require(fingerprints == RELEASE_PROGRAM, "Unsupported program pair; audit reader ABI again before extending the roster")
    fixed, switchable = word_swap(p1), word_swap(p2)
    return {"status": "PREPARATION_ONLY", "fighter_id": 20, "selectable": False,
            "p1_sha256": sha256(p1), "p2_sha256": sha256(p2),
            "state_row_bytes": roster.STATES_PER_FIGHTER * 5,
            "state_readers": audit_readers(fixed), "selector": audit_selector(fixed),
            "system_attack_group": audit_system_attack_group(fixed, switchable),
            "remaining_gates": ["prove separate state row and helper allocation", "qualify reader hooks without slowing native combat",
                                "allocate nonconflicting attack/collision data", "validate original or authorized fighter resources",
                                "validate CPU, P1/P2, all combat banks, endings and C32 in MAME"],
            "mame": "NOT_RUN", "assets_included": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Patcher OUT folder")
    parser.add_argument("--report", type=Path, help="Write a new JSON report (never overwrite)")
    args = parser.parse_args()
    report = json.dumps(audit(args.source), indent=2) + "\n"
    if args.report:
        with args.report.open("x", encoding="utf-8") as out:
            out.write(report)
    else:
        print(report, end="")


if __name__ == "__main__":
    main()

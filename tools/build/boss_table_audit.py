#!/usr/bin/env python3
"""Read-only table preflight for the three unlocked native bosses.

This verifies the released program's native class, animation-pointer,
selector, attack and collision table geometry.  It does not infer ending or
CPU AI dispatch from adjacent data, and it does not qualify gameplay.
"""

import argparse
import hashlib
import json
import struct
from pathlib import Path
from zipfile import ZipFile

import attack_contract
import roster
from fighter_contract import COMBAT_WINDOWS
from preview_rom import P1, P2, word_swap
from roster_integration_audit import RELEASE_PROGRAM


BOSSES = ((17, "Zeus"), (18, "NEO-DIO"), (19, "Son Gokuu"))
WINDOW = 0x100000


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def audit(source):
    with ZipFile(source / "whpdm.zip") as rom:
        p1, p2 = rom.read(P1), rom.read(P2)
    require(tuple(hashlib.sha1(data).hexdigest() for data in (p1, p2)) == RELEASE_PROGRAM,
            "Unsupported released P1/P2 pair")
    fixed = bytes(word_swap(p1))
    windows = attack_contract.load_combat_windows(source)
    attack_contract.audit_attack_layout(windows)
    roster.audit_fighter_state_tables(fixed)
    require(set(windows) == set(COMBAT_WINDOWS), "Incomplete combat bank set")

    bosses = []
    for fighter_id, name in BOSSES:
        index = fighter_id - 1  # RAM $6004 is one-based; native rows are zero-based.
        state_offset = index * roster.STATES_PER_FIGHTER
        classes = fixed[roster.CLASS_TABLE + state_offset:
                        roster.CLASS_TABLE + state_offset + roster.STATES_PER_FIGHTER]
        pointer_row = fixed[roster.SCRIPT_TABLE + 4 * state_offset:
                            roster.SCRIPT_TABLE + 4 * (state_offset + roster.STATES_PER_FIGHTER)]
        require(len(classes) == roster.STATES_PER_FIGHTER
                and len(pointer_row) == 4 * roster.STATES_PER_FIGHTER,
                f"Truncated state row for ID {fighter_id}")
        pointers = struct.unpack(">384I", pointer_row)
        banked = [(state, ptr) for state, ptr in enumerate(pointers) if ptr >= 0x200000]
        require(all(0x200000 <= ptr < 0x300000 and ptr % 2 == 0 for _, ptr in banked),
                f"Invalid banked script pointer for ID {fighter_id}")
        directions = [fixed[address + fighter_id] for address in roster.SELECTOR_DIRECTIONS]
        position = fixed[roster.SELECTOR_POSITIONS + fighter_id * 4:
                         roster.SELECTOR_POSITIONS + (fighter_id + 1) * 4]
        require(len(position) == 4 and any(position) and all(0 <= v < 20 for v in directions),
                f"Invalid selector row for ID {fighter_id}")
        # A nonzero target in every bank is not a validity proof.  These
        # pointers originate in the fixed table while the active 0x2xxxxx
        # window changes between Normal and the five DM arenas.
        banked_targets = []
        for state, ptr in banked:
            offsets = [windows[selector][ptr - 0x200000:ptr - 0x200000 + 8]
                       for selector in COMBAT_WINDOWS]
            require(all(len(value) == 8 for value in offsets), "Truncated banked target")
            banked_targets.append({"state": hex(state), "address": hex(ptr),
                                   "distinct_eight_byte_windows": len(set(offsets))})

        # Stage-specific DM payloads: selector 3 hosts the saw and selector 5
        # the spikes.  WHP-only bosses have no WH2 projection artwork, so the
        # first command immediately transfers to their native reaction state.
        # Selector 4 hosts both flame arenas and has four actual flame scripts.
        trap_states = {}
        for state, target_by_bank in ((0xB3, {3: 0xAE, 5: 0xA8}),
                                      (0xB7, {3: 0xB8, 5: 0xB8})):
            ptr = pointers[state] - 0x200000
            for selector, target in target_by_bank.items():
                script = windows[selector][ptr:ptr + 6]
                require(script == struct.pack(">HHH", 0xFFFC, target, 0),
                        f"ID {fighter_id} state {state:#x}: missing native trap fallback in bank {selector}")
            trap_states[hex(state)] = {str(k): hex(v) for k, v in target_by_bank.items()}
        for state in (0xC8, 0xC9, 0xCA, 0xCB):
            ptr = pointers[state] - 0x200000
            first = struct.unpack_from(">H", windows[4], ptr)[0]
            require(0 < first < 0xFF00,
                    f"ID {fighter_id} state {state:#x}: flame script absent in bank 4")
        for state, native in ((0xCE, 0xBE), (0xCF, 0xBF)):
            require(pointers[state] == pointers[native]
                    and classes[state] == classes[native],
                    f"ID {fighter_id} state {state:#x}: native lightning fallback changed")

        attack_rows = []
        for selector in COMBAT_WINDOWS:
            bank = windows[selector]
            rows = {}
            for spec in attack_contract.DIRECTORIES:
                slot = spec.directory - 0x200000 + index * 4
                target = struct.unpack_from(">I", bank, slot)[0]
                require(0x200000 <= target < 0x300000 and target % 2 == 0,
                        f"Invalid attack row for ID {fighter_id} in bank {selector}")
                payload = bank[target - 0x200000:target - 0x200000 + spec.row_size]
                require(len(payload) == spec.row_size and any(payload),
                        f"Empty attack row for ID {fighter_id} in bank {selector}")
                rows[hex(spec.site)] = {"address": hex(target), "sha256": digest(payload)}
            collision_start = attack_contract.COLLISION_BASE - 0x200000 + index * 0x80 * 4
            collision = bank[collision_start:collision_start + 0x80 * 4]
            require(len(collision) == 0x80 * 4, "Truncated collision pointer row")
            attack_rows.append({"selector": selector, "attack_directories": rows,
                                "collision_pointers_sha256": digest(collision)})
        bosses.append({"id": fighter_id, "name": name,
                       "native_state_row": {"classes_sha256": digest(classes),
                                            "scripts_sha256": digest(pointer_row),
                                            "class_distinct_values": len(set(classes)),
                                            "fixed_script_pointers": len(pointers) - len(banked),
                                            "banked_script_pointers": len(banked),
                                            "banked_targets": banked_targets},
                       "selector": {"directions": directions, "position": position.hex()},
                       "death_match_trap_scripts": {
                           "saw_and_spike_native_fallback": trap_states,
                           "flame_bank": 4, "flame_states": [hex(v) for v in (0xC8, 0xC9, 0xCA, 0xCB)],
                           "lightning_native_fallback": {"0xce": "0xbe", "0xcf": "0xbf"}},
                       "combat_banks": attack_rows})
    return {"status": "STATIC_TABLE_GEOMETRY_PASS", "scope": "released P1/P2 only",
            "p1_sha256": digest(p1), "p2_sha256": digest(p2), "bosses": bosses,
            "ending_dispatch": "NOT_IDENTIFIED_BY_THIS_AUDIT",
            "cpu_ai_dispatch": "NOT_IDENTIFIED_BY_THIS_AUDIT",
            "banked_script_reachability": "NOT_PROVEN_BY_STATIC_GEOMETRY",
            "gameplay_qualification": "NOT_RUN", "rom_written": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Patcher OUT folder")
    parser.add_argument("--report", type=Path, help="Write a new JSON report (never overwrite)")
    args = parser.parse_args()
    report = json.dumps(audit(args.source), indent=2) + "\n"
    if args.report:
        with args.report.open("x", encoding="utf-8") as file:
            file.write(report)
    else:
        print(report, end="")


if __name__ == "__main__":
    main()

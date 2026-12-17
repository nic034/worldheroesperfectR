#!/usr/bin/env python3
"""Read-only proof of indexed-table ownership in tempting P1 zero runs.

The short reader signatures are instruction contexts, not extracted assets.
No zero-filled byte is declared free. Some masks permit out-of-roster indices;
no proof of the complete caller ID domain is claimed.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path
from zipfile import ZipFile

from preview_rom import P1, P2, word_swap
from roster_integration_audit import RELEASE_PROGRAM

# (reader entry, table base, physically observed end, bytes per row,
# secondary index mask, access width, zero candidate start)
TABLES = (
    (0x35AE8, 0x35B16, 0x35D16, 16, 0x0F, 1, 0x35B30),
    (0x3962C, 0x39666, 0x39E66, 64, 0x1F, 2, 0x39A6A),
    (0x3A212, 0x3A316, 0x3A6F6, 32, 0x1F, 1, 0x3A47E),
    (0x3AC08, 0x3AD1C, 0x3B11C, 32, 0x1F, 1, 0x3AF7C),
    (0x3B124, 0x3B180, 0x3B980, 64, 0x3F, 1, 0x3B62C),
)
SIGNATURES = (
    (0x35AE8, "7000102d6004040000010240001f41f900035b16e948d0c00241000f12301000"),
    (0x3962C, "7200122d6004040100010241001fed492f0841f90003966641f01000"),
    (0x3964A, "322d60da926d0064044100d00241001fd2413b701000007c"),
    (0x3A212, "7000102d6004040000010240001fe54848e700c041f90003a26241f00000"),
    (0x3A230, "7200322d60da926d0064044100d00241001f43f90003a316e74843f1000012311000"),
    (0x3AC08, "7200122d6004040100010201001feb8941f90003ad1cd1c17200322d00660241001fd1c1720074001210"),
    (0x3B128, "7000102d6004040000010240001fed4841fb00467200322d0066044101000241003f12301000"),
    (0x49F8C, "7200122d6004d241d24141fa005c20701000122c60044e90"),
    (0x4D668, "760016286004040300010203001fe74b45f90005b904d4c33612"),
    (0x4C97C, "49f90005ba8c1e347000024700ff4e75"),
    (0x15C34, "3018d040d04022790005d51c2b71000060c4"),
    (0x4C9AC, "322d6050ee490c4100136504323c0012e54920701000"),
    (0x3A6F6, "4a6d46006700e4d6"),
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def interval(a, b):
    return {"start": hex(a), "end_exclusive": hex(b), "bytes": b - a}


def audit_fixed(fixed):
    require(len(fixed) == 0x100000, "Expected fixed 1 MiB P1 CPU window")
    for addr, sig in SIGNATURES:
        expected = bytes.fromhex(sig)
        require(fixed[addr:addr+len(expected)] == expected,
                f"Reader context mismatch at {addr:#x}")
    results = []
    for reader, base, end, size, mask, width, candidate in TABLES:
        require((end-base) % size == 0 and base+20*size <= end,
                "Invalid observed row geometry")
        require(not any(fixed[candidate:end]), f"Changed zero run at {candidate:#x}")
        # All five readers derive row from (fighter byte - 1) & 31;
        # ID20 uses row 19, even though no ID20 selection is published.
        row20 = base + 19*size
        results.append({
            "reader": hex(reader), "table": interval(base, end),
            "row_index": "(fighter_id - 1) & 31",
            "row_bytes": size, "observed_rows": (end-base)//size,
            "mask_addressable_rows": 32, "secondary_mask": hex(mask),
            "secondary_entry_bytes": width,
            "masked_last_row_inside_observed_table": base+32*size <= end,
            "id20_row": interval(row20, row20+size),
            "id20_row_all_zero": not any(fixed[row20:row20+size]),
            "former_candidate": interval(candidate, end),
            "ownership": "INDEXED_TABLE_NOT_FREE",
            "reuse_allowed": False,
        })
    # Existing direct per-fighter JSR table indexes one-based ID without subtract.
    dispatch = struct.unpack_from(">20I", fixed, 0x49FF4)
    require(min(dispatch) == 0x4A044 and all(v%2 == 0 and 0x4A044 <= v < 0x100000
                                            for v in dispatch),
            "Unexpected mode-specific fighter dispatch pointer array")
    # Adjacent live script pointer directory and its first pointed-to record.
    require(struct.unpack_from(">I", fixed, 0x5D51C)[0] == 0x6472C,
            "Unexpected adjacent script-directory header")
    pointers = struct.unpack_from(">304I", fixed, 0x6472C)
    require(min(pointers) == 0x64BEC and all(v%2 == 0 and 0x64BEC <= v < 0x65BFA
                                             for v in pointers),
            "Unexpected adjacent script-directory geometry")
    require(not any(fixed[0x32F6A:0x331DC]), "Changed unresolved zero run")
    return {
        "status": "BLOCKED_OWNERSHIP",
        "allocation_proven": False, "selectable": False, "rom_written": False,
        "decoded_indexed_tables": results,
        "unresolved_padding": {
            **interval(0x32F6A, 0x331DC),
            "ownership": "NO_CONFIRMED_READER_NOT_PROVEN_UNUSED",
            "reuse_allowed": False,
        },
        "one_based_dispatch": {
            "reader": "0x49f8c", "table": interval(0x49FF4, 0x4A044),
            "entries": len(dispatch), "id0_present": True,
            "id20_index_address": "0x4a044",
            "id20_overlaps_first_routine": min(dispatch) == 0x4A044,
            "bypass_all_state_readers_proven": False,
        },
        "in_place_class_extension": {
            "proposed": interval(0x5B904, 0x5BA84),
            "damage_resistance_reader": "0x4d668",
            "masked_damage_word_rows": interval(0x5B904, 0x5BA04),
            "remaining_unqualified_span": interval(0x5BA04, 0x5BA84),
            "next_known_table": "0x5ba8c", "next_reader": "0x4c97c",
            "safe": False,
        },
        "in_place_script_pointer_extension": {
            "proposed": interval(0x6472C, 0x64D2C),
            "adjacent_directory": interval(0x6472C, 0x64BEC),
            "entries": len(pointers), "header": "0x5d51c", "reader": "0x15c34",
            "first_record_overlap": interval(0x64BEC, 0x64D2C),
            "safe": False,
        },
        "attack_effect_group_clamp": {
            "reader": "0x4c9ac", "clamp": "group >= 19 maps to group 18",
            "directory_header": "0x2000c4", "effect": "requires qualification for new attack group",
        },
        "limitations": [
            "Five zero runs are portions of live indexed tables, not anonymous padding.",
            "The 31 physically observed rows of the 0x3a316 table are fewer than the masked 32-row address domain.",
            "ID20 row ownership in these tables does not grant ownership of any other row.",
            "No global caller-ID-domain or PC-relative/indirect reachability proof exists.",
            "No state/collision hook, dispatch modification or new allocation was installed.",
        ],
    }


def audit(source):
    with ZipFile(source/"whpdm.zip") as z:
        p1, p2 = (z.read(name) for name in (P1, P2))
    require(tuple(hashlib.sha1(data).hexdigest() for data in (p1,p2)) == RELEASE_PROGRAM,
            "Unsupported program pair; re-audit before using findings")
    selector_bank = bytes(word_swap(p2))[:0x100000]
    # Absolute JSR-shaped matches in the selector bank are not part of a
    # proven live call graph; conservatively retain their possible targets.
    bank_calls = []
    for address, target in ((0x267626, 0x35B5C), (0x267652, 0x35BA4),
                            (0x267672, 0x35BA4), (0x267722, 0x35BA4),
                            (0x267794, 0x35BA4), (0x2677B4, 0x35BA4)):
        index = address - 0x200000
        require(selector_bank[index:index+6] == struct.pack(">HI", 0x4EB9, target),
                f"Selector-bank JSR form changed at {address:#x}")
        bank_calls.append({"site": hex(address), "target": hex(target),
                           "reachability_proven": False})
    return {"p1_sha256": hashlib.sha256(p1).hexdigest(),
            "p2_sha256": hashlib.sha256(p2).hexdigest(),
            "selector_bank_absolute_jsr_forms": bank_calls,
            **audit_fixed(bytes(word_swap(p1))[:0x100000])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    output = json.dumps(audit(args.source), indent=2) + "\n"
    if args.report:
        with args.report.open("x", encoding="utf-8") as f:
            f.write(output)
    else:
        print(output, end="")


if __name__ == "__main__":
    main()

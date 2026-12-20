#!/usr/bin/env python3
"""Read-only preflight of the native CPU-pattern and ending routes for IDs 17–19.

This checks machine words and table bounds in an exact compact program pair.
It does not execute the AI, render ending assets, or qualify victory dialogue.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path
from zipfile import ZipFile


P1_SHA1 = {
    "7254d41c9351beabc21aaf56396b4f44b29f0cd3": "native Zeus ending entry",
    "34056f2853df834d4af72aec0ec82d729c5b3873": "Zeus credits fallback scratch",
    "1f924bc1402e95876c2e563621180eea3f15f7a4": "synchronous ending bank handoff",
    "c883ff8a8e0a0e1b09b658ebcc1339e668376731": "synchronous handoff with DM camera reset",
}
P2_SHA1 = {
    "6d4a61d23c5e6cbf96e8b9f2c03fca9815d2a4ff": "oil-guard release",
    "d242ef038acb29d8e8612ccccdeb686529bf95e2": "campaign-reset candidate",
}
FIGHTERS = {17: "Zeus", 18: "NEO-DIO", 19: "Son Gokuu"}
BOSS_AI = {17: 0x21E3E0, 18: 0x21ECBC, 19: 0x21F598}
BOSS_ENDINGS = {17: 0x2011C, 18: 0x296A0, 19: 0x2A07E}
BANK_SIZE = 0x100000


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def cpu_order(data: bytes) -> bytes:
    require(len(data) % 2 == 0, "Odd program byte count")
    out = bytearray(len(data))
    out[0::2], out[1::2] = data[1::2], data[0::2]
    return bytes(out)


def be32(data: bytes, address: int) -> int:
    return struct.unpack_from(">I", data, address)[0]


def exact(data: bytes, address: int, signature: str, label: str) -> None:
    expected = bytes.fromhex(signature)
    require(data[address:address + len(expected)] == expected,
            f"{label} changed at {address:#x}")


def audit(source: Path) -> dict:
    with ZipFile(source / "whpdm.zip") as rom:
        p1_raw, p2_raw = rom.read("whpr-p1.p1"), rom.read("whpr-p2.p2")
    p1_hash, p2_hash = (hashlib.sha1(data).hexdigest() for data in (p1_raw, p2_raw))
    require(p1_hash in P1_SHA1 and p2_hash in P2_SHA1,
            "Unsupported program pair; re-audit native dispatch")
    require(len(p1_raw) == 2 * BANK_SIZE and len(p2_raw) == 6 * BANK_SIZE,
            "Unexpected compact program layout")
    p1, p2 = cpu_order(p1_raw), cpu_order(p2_raw)
    fixed = p1[:BANK_SIZE]
    windows = {0: p1[BANK_SIZE:]}
    windows.update({selector: p2[(selector - 1) * BANK_SIZE:selector * BANK_SIZE]
                    for selector in range(2, 7)})

    # 0x201C36 reads the current actor's one-based $6004(a5), subtracts one,
    # and indexes a contiguous long-pointer row at 0x201DA6.
    ai_entry = "50ed640341f900201da67000102d60045300d040d04020700000"
    pointers = []
    for selector, bank in windows.items():
        exact(bank, 0x1C36, ai_entry, f"selector {selector} AI indexer")
        current = [be32(bank, 0x1DA6 + fighter * 4) for fighter in range(19)]
        require(all(0x215000 <= a < 0x220000 and a % 2 == 0 for a in current)
                and current == sorted(set(current)), f"selector {selector}: invalid AI pointer row")
        if pointers:
            require(current == pointers, f"selector {selector}: AI pointer row diverged")
        else:
            pointers = current
        if selector == 0:
            exact(bank, 0x1CA8, "1b406406b02d6407", "normal native AI step")
            exact(bank, 0x0000, "4ef900200292", "normal native AI vector")
        else:
            exact(bank, 0x1CA8, "4ef9002f908a", f"selector {selector} DM AI filter hook")
            exact(bank, 0xF908A, "48e760401200020100f06668", f"selector {selector} DM filter entry")
            exact(bank, 0x0000, "4ef9002f9110", f"selector {selector} DM AI vector")
            exact(bank, 0xF9110, "4eb900200292", f"selector {selector} native AI call")

    ai_rows = []
    for fighter, name in FIGHTERS.items():
        start = pointers[fighter - 1]
        end = pointers[fighter] if fighter < 19 else 0x21FE74
        require(start == BOSS_AI[fighter] and end - start == 0x8DC,
                f"ID {fighter}: unexpected native AI row boundary")
        row = windows[0][start - 0x200000:end - 0x200000]
        offsets = struct.unpack_from(">256H", row)
        require(all(offset % 4 == 0 and 0x200 + offset + 4 <= len(row)
                    for offset in offsets), f"ID {fighter}: AI pattern offset outside its row")
        require(all(bank[start - 0x200000:end - 0x200000] == row
                    for bank in windows.values()), f"ID {fighter}: AI patterns vary by combat bank")
        ai_rows.append({"id": fighter, "name": name, "address": hex(start),
                        "bytes": len(row), "mode_offsets": len(offsets),
                        "max_pattern_offset": hex(max(offsets)), "sha256": sha256(row)})

    # Native Normal ladder uses one of eight deterministic opponent orders.
    # The ID-18 final boss is exempt from the mirror substitution; if the
    # selected fighter is Zeus (ID 17), its stage-0A slot substitutes one of
    # eight regular fighters selected by $305D.
    exact(fixed, 0x1106C, "0c000012672c", "NEO-DIO mirror exception")
    orders = [list(fixed[0x110FE + 16 * index:0x110FE + 16 * index + 12])
              for index in range(8)]
    stages = [list(fixed[0x110BE + 16 * index:0x110BE + 16 * index + 12])
              for index in range(4)]
    zeus_substitutes = list(fixed[0x1118E:0x11196])
    require(all(row[10:] == [17, 18] for row in orders)
            and all(row[10:] == [0x0A, 0x0B] for row in stages)
            and zeus_substitutes == [6, 2, 2, 7, 7, 6, 11, 7],
            "Native boss ladder or Zeus substitution changed")

    # Fixed-ROM post-match dispatcher: state 7 branches at twelve completed
    # opponents, then runs the selected fighter ending and shared credits.
    require(be32(fixed, 0xFEC8 + 7 * 4) == 0x10840,
            "Native state 7 handler pointer changed")
    exact(fixed, 0x11F88, "1d7c00073004", "post-win state 7 transition")
    exact(fixed, 0x10840, "0c2e000c6216", "twelve-opponent ending gate")
    exact(fixed, 0x1084A, "4eb90001ceba", "next-match branch")
    helper = P1_SHA1[p1_hash] in ("synchronous ending bank handoff",
                                   "synchronous handoff with DM camera reset")
    camera_reset = P1_SHA1[p1_hash] == "synchronous handoff with DM camera reset"
    exact(fixed, 0x108F4,
          "4eb90002011e4eb90002ac98" if helper else "4eb9000200284eb90002ac98",
          "ending then credits branch")
    exact(fixed, 0xFF2C, "4e4f00014664", "Game Over bank-exit trap")
    exact(fixed, 0x2006C, "7000102860045340d040d040", "selected-character ending index")
    # The selected player is chosen through $414E, so this dispatch accepts
    # either P1 or P2. Runtime qualification of both paths is separate.
    exact(fixed, 0x20046, "41ee80000c2e0001414e", "ending selected-player side")
    endings = [be32(fixed, 0x2009C + fighter * 4) for fighter in range(19)]
    require(all(0x20000 <= a < 0x2B000 and a % 2 == 0 for a in endings)
            and len(set(endings)) == 19, "Ending pointer row invalid")
    for fighter, entry in BOSS_ENDINGS.items():
        require(endings[fighter - 1] == entry, f"ID {fighter}: ending entry changed")
        require(fixed[entry:entry + 8] not in (b"\0" * 8, b"\xff" * 8),
                f"ID {fighter}: empty ending code")
    exact(fixed, 0x2007C, "4e90303c00f1", "return from selected ending")
    exact(fixed, 0x200FC, "0002011c", "secondary Zeus preview pointer")
    exact(fixed, 0x200E8, "000201be", "next fighter ending boundary")
    if helper:
        exact(fixed, 0x2011C, "4e75", "Zeus shared-credits return")
        exact(fixed, 0x2011E,
              ("0c2e0002df02650a4eb9002f9b8e426e020e4eb9000200284e75"
               if camera_reset else
               "0c2e0002df0265064eb9002f9b8e4eb9000200284e75"),
              "synchronous ending bank handoff")
    else:
        exact(fixed, 0x2011C,
              "4e750000d1c2" if P1_SHA1[p1_hash] == "Zeus credits fallback scratch"
              else "4eb90000d1c2", "Zeus ending entry and leftover operand")
    exact(fixed, 0x2ACF4, "1d7c001f3005", "shared final scene stage")
    montage = list(fixed[0x2B189:0x2B189 + 19])
    require(sorted(montage) == list(range(1, 20)), "Credits montage excludes a native fighter")
    exact(windows[0], 0xF7A40, "002ff130002ff14c", "bank 0 ending-resource signature")
    # Source-level route for the optional DM bank exit. This table is present
    # in all five DM banks, but its activation is a runtime question.
    dm_exit = []
    for selector in range(2, 7):
        bank = windows[selector]
        exact(bank, 0xF92A4, "4a3900105f0d672c", f"selector {selector} original VBL entry")
        exact(bank, 0xFFFF2, "ffffffffffffffffffffffffffff",
              f"selector {selector} unoccupied bank tail")
        exact(bank, 0xF88D0, "00014664002f9b88", f"selector {selector} Game Over relay")
        exact(bank, 0xF9B88, "48790001466440e7007c0700", f"selector {selector} DM bank exit")
        exact(bank, 0xF9B8E,
              "40e7007c0700422edf02422edf0d33fc0002003c000c"
              "4879000091fc4ef9000091ea", f"selector {selector} synchronous leave routine")
        require(bank[0xF7A40:0xF7A48] != windows[0][0xF7A40:0xF7A48],
                f"selector {selector} aliases bank 0 resource signature")
        dm_exit.append({"selector": selector, "game_over_exit": "0x2f9b88"})

    return {"status": "STATIC_DISPATCH_PASS", "scope": "machine words and pointer bounds only",
            "release_label": P2_SHA1[p2_hash], "p1_label": P1_SHA1[p1_hash],
            "p1_sha1": p1_hash, "p2_sha1": p2_hash,
            "p1_sha256": sha256(p1_raw), "p2_sha256": sha256(p2_raw),
            "cpu_ai": {"entry": "0x201c36", "pointer_table": "0x201da6",
                       "fighter_rows": ai_rows, "normal_vector": "0x200292",
                       "dm_filter": "0x2f908a", "dm_native_ai_call": "0x2f9110"},
            "normal_boss_ladder": {"opponent_table": "0x110fe", "rows": 8,
                                   "stage_table": "0x110be", "boss_stages": ["0x0a", "0x0b"],
                                   "ordinary_bosses": [17, 18],
                                   "zeus_selected_substitutes_by_index": zeus_substitutes,
                                   "neo_dio_mirror_allowed": True},
            "ending": {"post_win_state_7": "0x11f88", "state_7_handler": "0x10840",
                       "completed_opponents_ram": "0x10e216", "threshold": 12,
                       "next_match": "0x1ceba", "fighter_ending_dispatch": "0x20028",
                       "ending_entries": [{"id": fighter, "name": name,
                                           "address": hex(BOSS_ENDINGS[fighter])}
                                          for fighter, name in FIGHTERS.items()],
                       "shared_credits": "0x2ac98", "credits_montage_ids": montage,
                       "synchronous_bank_handoff": "0x2011e" if helper else None,
                       "dm_camera_flag_clear": "0x10820e" if camera_reset else None,
                       "mapped_bank_0_signature": "002f:f130:002f:f14c",
                       "game_over_bank_exit": dm_exit},
            "runtime_ai_both_sides": "NOT_PROVEN", "ending_pixels_and_credits": "NOT_RUN",
            "victory_quote_dispatch": "NOT_IDENTIFIED", "rom_written": False}


def main() -> None:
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

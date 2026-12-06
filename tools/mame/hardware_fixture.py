#!/usr/bin/env python3
"""Build an original Neo Geo cartridge for testing the hardware observer.

No WHP, WH2 or BIOS bytes are included.  This is a sensor fixture, not a game
or hardware qualification ROM.  hardware_fixture.lua takes control of its
68000 after BIOS startup and executes each intentional fault from work RAM.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct
import zlib
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


CARTRIDGE = "whprdiag"
PROGRAM_SIZE = 0x800000
SPRITE_BYTES = 0x100000
CASES = {
    "baseline": {
        "expected_codes": [],
        "description": "Word bank/VRAM writes and regular low-byte watchdog kicks.",
    },
    "port_alias": {
        "expected_codes": ["BANK_PORT_ALIAS"],
        "description": "Word write at 0x2fffe0, outside the WHPR bank-register contract.",
    },
    "bank_byte": {
        "expected_codes": ["BANK_BYTE"],
        "description": "Low-byte bank write at 0x2ffff1 instead of the WHPR word access.",
    },
    "bank_range": {
        "expected_codes": ["BANK_RANGE"],
        "description": "Select bank 7 in an 8 MiB image whose valid selectors are 0..6.",
    },
    "bank_irq": {
        "expected_codes": ["BANK_IRQ_ACTIVE"],
        "description": "Select bank 1 with DMACT=2, RASOK=1 and 68000 SR=0x2000.",
    },
    "bank_window": {
        "expected_codes": ["BANK_WINDOW_MISMATCH"],
        "fault_address": 0x201010,
        "description": "Explicit emulator fault injection corrupts one sampled bank ROM word, then restores it; not a CPU ROM write.",
    },
    "fixed_window": {
        "expected_codes": ["FIXED_WINDOW_MISMATCH"],
        "fault_address": 0x1010,
        "description": "Explicit emulator fault injection corrupts one sampled fixed ROM word, then restores it; not a CPU ROM write.",
    },
    "vram_byte": {
        "expected_codes": ["VRAM_BYTE"],
        "description": "High-byte write to the VRAM data port at 0x3c0002.",
    },
    "watchdog_gap": {
        "expected_codes": ["WATCHDOG_GAP"],
        "allowed_codes": ["UNEXPECTED_RESET"],
        "expected_reset_mapping_gap_systems": ["neogeo"],
        "description": "Stop watchdog kicks after one CPU kick; MVS may also reset.",
    },
    "reset": {
        "expected_codes": ["UNEXPECTED_RESET"],
        "expected_reset_mapping_gap_systems": ["neogeo"],
        "description": "Request a MAME soft reset without declaring it to the observer.",
    },
}

# The debugger's native hook observes vectors 2..11. BUS_ERROR needs an
# external bus-error source; an ordinary unmapped Neo Geo read is not one.
# It is reported if seen, but the selftest does not claim to exercise it.
EXCEPTION_CASES = {
    "cpu_address": (3, "CPU_ADDRESS_ERROR"),
    "cpu_illegal": (4, "CPU_ILLEGAL_INSTRUCTION"),
    "cpu_divide": (5, "CPU_DIVIDE_BY_ZERO"),
    "cpu_chk": (6, "CPU_CHK"),
    "cpu_trapv": (7, "CPU_TRAPV"),
    "cpu_privilege": (8, "CPU_PRIVILEGE_VIOLATION"),
    "cpu_trace": (9, "CPU_TRACE"),
    "cpu_line_a": (10, "CPU_LINE_A"),
    "cpu_line_f": (11, "CPU_LINE_F"),
    "cpu_illegal_startup": (4, "CPU_ILLEGAL_INSTRUCTION"),
}
for _name, (_vector, _code) in EXCEPTION_CASES.items():
    CASES[_name] = {
        "expected_codes": [_code] if _vector <= 8 else [],
        "expected_review_codes": [_code] if _vector >= 9 else [],
        "exception_vector": _vector,
        "exception_phase": "startup" if _name.endswith("_startup") else "armed",
        "description": "CPU takes vector %d and recovers via the original synthetic handler and RTE." % _vector,
    }
CASES["vector_reads"] = {
    "expected_codes": [],
    "description": "CPU reads exception vectors as data; no exception may be reported.",
}
CASES["trap15"] = {
    "expected_codes": [], "exception_vector": 47,
    "description": "CPU executes TRAP #15 and recovers; normal game dispatch is excluded from fault monitoring.",
}
VIDEO_CASES = {
    "video_integrity": {"expected_codes": [], "description": "Known words in FIX and SCB1-4, with VRAM modulo and wraps."},
    "vram_readback": {"expected_codes": ["VRAM_READBACK_MISMATCH"],
                      "description": "Explicit emulator corruption in SCB1 and FIX, restored separately."},
    "sprite_range": {"expected_codes": [], "expected_review_codes": ["SPRITE_TILE_RANGE"],
                     "description": "68000 writes a tile beyond the synthetic C ROM to an enabled strip."},
    "vram_address": {"expected_codes": ["VRAM_ADDRESS_MISMATCH"],
                     "description": "Explicit emulator offset divergence, with unchanged VRAM contents."},
}
CASES.update(VIDEO_CASES)


def _word(value: int) -> bytes:
    return struct.pack(">H", value)


def _long(value: int) -> bytes:
    return struct.pack(">I", value)


def _move_byte(value: int, address: int) -> bytes:
    return _word(0x13FC) + _word(value & 0xFF) + _long(address)


def _program() -> bytes:
    # Distinct constant words make all seven bank windows distinguishable.
    data = bytearray().join(_word(0xB000 + bank) * 0x80000 for bank in range(8))
    data[:0x400] = bytes(0x400)
    data[:8] = _long(0x10FFF0) + _long(0x200)
    for vector in range(2, 64):
        data[vector * 4 : vector * 4 + 4] = _long(0x300)
    for vector in (*range(2, 12), 47):
        data[vector * 4 : vector * 4 + 4] = _long(0x10e800 + vector * 0x20)

    # Minimal original cartridge header and entry stubs.  The test does not
    # claim to exercise a normal game boot: Lua redirects the CPU at frame 500.
    data[0x100:0x108] = b"NEO-GEO\0"
    data[0x108:0x10A] = _word(0xF17E)
    data[0x10A:0x10E] = _long(PROGRAM_SIZE)
    data[0x10E:0x112] = _long(0x100000)
    data[0x112:0x114] = _word(0)
    for address in (0x122, 0x128, 0x12E, 0x134):
        data[address : address + 6] = _word(0x4EF9) + _long(0x200)
    signature = b"SYNTHETIC WHPR HW FIXTURE v1\0"
    data[0x180 : 0x180 + len(signature)] = signature

    # Idle with IRQs masked and valid watchdog traffic.  The delay is a local
    # CPU loop, not an assertion about boot or scenario event timings.
    code = bytearray(_word(0x46FC) + _word(0x2700))  # MOVE.W #$2700,SR
    loop = len(code)
    code += _move_byte(0, 0x300001)
    code += _word(0x323C) + _word(0x1FFF)  # MOVE.W #$1fff,D1
    code += _word(0x51C9) + _word(0xFFFE)  # DBRA D1,*
    branch = len(code)
    code += _word(0x6000) + _word((loop - (branch + 2)) & 0xFFFF)
    data[0x200 : 0x200 + len(code)] = code
    # Interrupt vectors acknowledge the LSPC and RTE. The exception controls
    # install original recovery handlers in RAM before redirecting the CPU.
    data[0x300:0x30A] = bytes.fromhex("33fc 0007 003c000c 4e73")
    return bytes(data)


def _word_swap(data: bytes) -> bytes:
    swapped = bytearray(len(data))
    swapped[0::2], swapped[1::2] = data[1::2], data[0::2]
    return bytes(swapped)


def build_fixture(output: Path) -> dict:
    """Write a deterministic software-list ZIP, XML and provenance manifest."""
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    hashpath = output / "hash"
    hashpath.mkdir(exist_ok=True)
    # The Z80 does only DI/HALT/JR; graphics and audio sample data are blank.
    m1 = bytes.fromhex("f3 76 18 fd") + bytes(0x10000 - 4)
    parts = {
        "diag-p.bin": _word_swap(_program()),
        "diag-s.bin": bytes(0x20000),
        "diag-m.bin": m1,
        "diag-va.bin": bytes(0x80000),
        "diag-vb.bin": bytes(0x80000),
        "diag-c.bin": bytes(SPRITE_BYTES),
    }
    zip_path = output / f"{CARTRIDGE}.zip"
    with ZipFile(zip_path, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name, payload in parts.items():
            info = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, payload, compresslevel=9)

    areas = (
        ("maincpu", "diag-p.bin", ' width="16" endianness="big"', ' loadflag="load16_word_swap"'),
        ("fixed", "diag-s.bin", "", ""),
        ("audiocpu", "diag-m.bin", "", ""),
        ("ymsnd:adpcma", "diag-va.bin", "", ""),
        ("ymsnd:adpcmb", "diag-vb.bin", "", ""),
        ("sprites", "diag-c.bin", "", ""),
    )
    xml = [
        '<?xml version="1.0"?>',
        '<!DOCTYPE softwarelist SYSTEM "softwarelist.dtd">',
        '<softwarelist name="neogeo" description="WHPR observer synthetic fixtures">',
        f'  <software name="{CARTRIDGE}">',
        '    <description>WHPR original synthetic observer diagnostic</description>',
        '    <year>2026</year>',
        '    <publisher>WHPR diagnostic fixture</publisher>',
        '    <sharedfeat name="compatibility" value="MVS,AES" />',
        '    <part name="cart" interface="neo_cart">',
        '      <feature name="slot" value="rom" />',
    ]
    for area, name, attributes, flags in areas:
        payload = parts[name]
        xml.append(f'      <dataarea name="{area}" size="0x{len(payload):x}"{attributes}>')
        xml.append(
            f'        <rom name="{name}" size="0x{len(payload):x}" offset="0x0" '
            f'crc="{zlib.crc32(payload):08x}" sha1="{hashlib.sha1(payload).hexdigest()}"{flags} />'
        )
        xml.append("      </dataarea>")
    xml += ["    </part>", "  </software>", "</softwarelist>"]
    (hashpath / "neogeo.xml").write_text("\n".join(xml) + "\n", encoding="utf-8")
    program_path = output / "program.bin"
    program_path.write_bytes(parts["diag-p.bin"])

    result = {
        "synthetic": True,
        "scope": "Observer sensor validation only; no WHPR gameplay or physical hardware claim.",
        "rompath": str(output),
        "hashpath": str(hashpath),
        "cartridge": CARTRIDGE,
        "zip": str(zip_path),
        "program": str(program_path),
        "sha256": hashlib.sha256(zip_path.read_bytes()).hexdigest(),
        "program_size": PROGRAM_SIZE,
        "valid_bank_selectors": list(range(7)),
        "cases": CASES,
        "native_exception_vectors_not_exercised": [2],
        "files": {
            name: {"size": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
            for name, payload in parts.items()
        },
        "manifest": str(output / "manifest.json"),
    }
    (output / "manifest.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(build_fixture(args.output), indent=2))


if __name__ == "__main__":
    main()

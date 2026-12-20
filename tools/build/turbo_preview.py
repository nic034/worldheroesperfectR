#!/usr/bin/env python3
"""Build a disposable native Turbo MAME candidate from the pinned compact kit."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from preview_rom import HISTORICAL_PROGRAM, P1, P1_SHA1, pinned_program, word_swap, write_candidate
from verify_exports import require
from jump_direction import apply_direction_delay_fix

ORIGIN = 0x2CD2C
LIMIT = 0x2CED0
MOTION_ORIGIN = 0x2F2D0
MOTION_LIMIT = 0x2F410
RECOVERY_ORIGIN = 0x2EC40
RECOVERY_LIMIT = 0x2ED34
ROSTER_ORIGIN = 0x2ED40
ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'src/asm/turbo_preview.s'
MOTION_SOURCE = ROOT / 'src/asm/turbo_move.s'
RECOVERY_SOURCE = ROOT / 'src/asm/turbo_recovery.s'
TURBO_PROGRAMS = (
    HISTORICAL_PROGRAM,
    (P1_SHA1, 'b927716a759e8920e9d2544374e287d9d438d5fd'),
    ('28d2c9ea8e36e477dfa82fc91dc67393d0c1a201', '78b84835878bf8d061bbb17f2770f163a414a989'),
    ('b899413feb43c79a0b40aa4091b8e06a3928a0b1', '78b84835878bf8d061bbb17f2770f163a414a989'),
    ('3330b718582335535d92e496c38fb959ec5433eb', '78b84835878bf8d061bbb17f2770f163a414a989'),
    ('b677f4b13dbbd7a592b0e412a876ab66a11ea6d1', 'c34e562c98b92044273420d8c677a7eef7bc7763'),
    ('b677f4b13dbbd7a592b0e412a876ab66a11ea6d1', 'a4583f061b1d06f931f61af331657b8a6a5af195'),
    ('7254d41c9351beabc21aaf56396b4f44b29f0cd3', 'a4583f061b1d06f931f61af331657b8a6a5af195'),
    ('7254d41c9351beabc21aaf56396b4f44b29f0cd3', '8fc806d41284e8946c2db49cbf360f114b48f6ab'),
    ('7254d41c9351beabc21aaf56396b4f44b29f0cd3', '06eb49c1e40f11e28838fc30387ddc38ea1830ec'),
    ('7254d41c9351beabc21aaf56396b4f44b29f0cd3', 'f53c81e4767a41a41eaeac874718a13ed8f016a1'),
    ('7254d41c9351beabc21aaf56396b4f44b29f0cd3', '6d4a61d23c5e6cbf96e8b9f2c03fca9815d2a4ff'),
    ('c883ff8a8e0a0e1b09b658ebcc1339e668376731', 'd242ef038acb29d8e8612ccccdeb686529bf95e2'),
)


def assemble(source, origin, entry):
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        obj, elf, payload = (work / name for name in ('turbo.o', 'turbo.elf', 'turbo.bin'))
        subprocess.run(['m68k-linux-gnu-as', '-m68000', '-o', obj, source], check=True)
        subprocess.run(['m68k-linux-gnu-ld', '-e', entry, '-Ttext', hex(origin),
                        '-o', elf, obj], check=True)
        subprocess.run(['m68k-linux-gnu-objcopy', '-j', '.text', '-O', 'binary', elf, payload], check=True)
        symbols = {}
        for line in subprocess.check_output(['m68k-linux-gnu-nm', elf], text=True).splitlines():
            fields = line.split()
            if len(fields) == 3 and fields[2].startswith('turbo_'):
                symbols[fields[2]] = int(fields[0], 16)
        return payload.read_bytes(), symbols


def build(source, destination, *, neo=False, fast_recovery=False, reserve_roster=False):
    original, _ = pinned_program(source, accepted=TURBO_PROGRAMS)
    payload, symbols = assemble(SOURCE, ORIGIN, 'turbo_select')
    require(ORIGIN + len(payload) <= LIMIT, 'Turbo preview exceeds its candidate reservation')
    motion, motion_symbols = assemble(MOTION_SOURCE, MOTION_ORIGIN, 'turbo_move')
    require(MOTION_ORIGIN + len(motion) <= MOTION_LIMIT, 'Turbo movement exceeds its reservation')
    require(motion_symbols['turbo_standard_step'] == 0x2F2EA, 'Update the MAME observer for the Standard movement write')
    symbols.update(motion_symbols)
    rom = word_swap(original)

    def replace(address, expected, updated):
        require(len(expected) == len(updated) and rom[address:address + len(expected)] in (expected, updated),
                f'Unexpected P1 bytes at {address:#x}')
        rom[address:address + len(updated)] = updated

    # The selector reuses the all-zero stock direction-delay table. The
    # decoder must return its original constant zero rather than code bytes.
    apply_direction_delay_fix(rom)
    replace(ORIGIN, bytes(len(payload)), payload)
    replace(MOTION_ORIGIN, bytes(len(motion)), motion)
    replace(0x1D7C0, bytes.fromhex('303c00857208'), b'\x4e\xb9' + symbols['turbo_select'].to_bytes(4, 'big'))
    replace(0x16088, bytes.fromhex('4eb900009c46'), b'\x4e\xf9' + symbols['turbo_move'].to_bytes(4, 'big'))
    replace(0xD8DE, bytes.fromhex('4eb9000091e0'), b'\x4e\xb9' + symbols['turbo_reset'].to_bytes(4, 'big'))
    if fast_recovery:
        code, recovery_symbols = assemble(RECOVERY_SOURCE, RECOVERY_ORIGIN, 'turbo_recovery')
        require(RECOVERY_ORIGIN + len(code) <= RECOVERY_LIMIT, 'Turbo recovery exceeds its candidate reservation')
        replace(RECOVERY_ORIGIN, bytes(len(code)), code)
        symbols.update(recovery_symbols)
        replace(0x156D0, bytes.fromhex('426d60e01b4060e0'),
                b'\x4e\xb9' + symbols['turbo_recovery'].to_bytes(4, 'big') + b'\x4e\x71')
    if reserve_roster:
        from roster import audit_fighter_state_tables, relocate_selector_tables

        fixed, banked = audit_fighter_state_tables(rom)
        print(f'Fighter script pointers verified: {fixed} fixed, {banked} banked')
        rom = relocate_selector_tables(rom, ROSTER_ORIGIN)
    write_candidate(source, destination, {P1: word_swap(rom)},
                    neo_name='WHPR_Turbo_Preview.neo' if neo else None)
    (destination / 'turbo-symbols.json').write_text(json.dumps(symbols, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Patcher OUT folder')
    parser.add_argument('destination', type=Path, help='New candidate folder')
    parser.add_argument('--neo', action='store_true', help='Also build the standard MiSTer-compatible NEO layout')
    parser.add_argument('--fast-recovery', action='store_true',
                        help='Include the experimental two-tick recovery change for three identified moves')
    parser.add_argument('--reserve-roster', action='store_true',
                        help='Relocate cursor tables with a reserved and unreachable fighter ID 20')
    options = parser.parse_args()
    build(options.source, options.destination, neo=options.neo, fast_recovery=options.fast_recovery,
          reserve_roster=options.reserve_roster)

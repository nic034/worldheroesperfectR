#!/usr/bin/env python3
"""ROM-free 68000 machine-code probe for a fragmented additional state row.

This emits original helper instructions into a synthetic address space ONLY.
It is not a ROM patcher or a full CPU emulator. No address is an allocation
claim. The restricted executor independently decodes the emitted machine
words, compares the base-load boundary with the existing abstract model, and
counts nominal MC68000 clocks (no bus waits, interrupts or prefetch effects).
"""
from __future__ import annotations

from dataclasses import dataclass
import argparse
import hashlib
import json
from pathlib import Path
import struct
from typing import Mapping

from fighter_contract import NATIVE_STATE_COUNT, EXTENDED_STATE_COUNT
from state_reader_model import (
    FragmentedLayout, Registers, ABIS, ABI_BY_SITE, evaluate_reader,
    CCR_N, CCR_Z, CCR_V, CCR_C,
)

# Synthetic-only addresses, deliberately unrelated to the candidate padding.
LAYOUT = FragmentedLayout(0x10000, 0x20000, 0x40000, (0x90000, 0x81000, 0x88000))
ORIGIN = 0xB0000
POINTER = 0xA0000
STACK = 0x10FFF0
# MC68000 nominal timing from M68000 User's Manual / NeoGeoDev timing tables:
# https://wiki.neogeodev.org/index.php/68k_instructions_timings
# MOVE from SR -(An): 8+6; JSR absolute long: 20; RTR: 20.
BASELINE = {'class': 12, 'script': 20}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def word(value):
    return struct.pack('>H', value)


def long(value):
    return struct.pack('>I', value)


class Emitter:
    """Small explicit encoding subset; all branches are checked byte offsets."""

    def __init__(self):
        self.data = bytearray()
        self.labels = {}
        self.branches = []
        self.listing = ['.text']

    def label(self, name):
        require(name not in self.labels, 'Duplicate label')
        self.labels[name] = len(self.data)
        self.listing.append(name + ':')

    def inst(self, opcode, extra, source):
        self.data += word(opcode) + extra
        self.listing.append('    ' + source)

    def cmp(self, immediate, size):
        self.inst(0x0C40 if size == 2 else 0x0C80,
                  word(immediate) if size == 2 else long(immediate),
                  f'cmpi.{"w" if size == 2 else "l"} #0x{immediate:x},%d0')

    def branch(self, condition, label):
        opcode, mnemonic = {'cc': (0x6400, 'bcc'), 'cs': (0x6500, 'bcs'),
                            'ne': (0x6600, 'bne')}[condition]
        self.branches.append((len(self.data), opcode, label))
        self.inst(opcode, b'', f'{mnemonic} {label}')

    def lea(self, address, reg):
        self.inst(0x41F9 | (reg << 9), long(address), f'lea 0x{address:x},%a{reg}')

    def move_script(self, pointer):
        self.inst(0x2079, long(pointer), f'move.l 0x{pointer:x},%a0')

    def save_ccr(self):
        # LLVM 19's M68k parser misencodes MOVE.W SR,-(SP). Explicit word.
        self.inst(0x40E7, b'', '.short 0x40e7')

    def finish(self):
        self.inst(0x4E77, b'', '.short 0x4e77')

    def invalid(self):
        # Diagnostic only: exception processing is outside this probe.
        self.inst(0x44DF, b'', '.short 0x44df')
        self.inst(0x4AFC, b'', 'illegal')

    def result(self):
        for offset, opcode, label in self.branches:
            displacement = self.labels[label] - (offset + 2)
            require(-128 <= displacement <= 127 and displacement != 0, 'Branch not encodable as byte')
            self.data[offset:offset + 2] = word(opcode | (displacement & 255))
        return bytes(self.data), dict(self.labels), '\n'.join(self.listing) + '\n'


@dataclass(frozen=True)
class Probe:
    code: bytes
    labels: Mapping[str, int]
    assembly: str
    layout: FragmentedLayout
    pointer: int


def build_probe(layout=LAYOUT, pointer=POINTER, *, compact=True, extension_only=False):
    """Emit three original helper entries; never reads an actual game ROM.

    Share identical page-0/page-1 and failure tails across the two script
    ABIs. Keep each page-2 fall-through local to avoid a taken branch or
    extra instruction. compact=False retains the independently qualified
    reference encoding for regression comparisons. extension_only=True
    emits a separate, fail-closed entry for a caller that has already routed
    the additional slot. Native readers stay outside this helper; no actual
    producer routing or production allocation is established by this probe.
    """
    require(isinstance(layout, FragmentedLayout) and layout.page_entries == 128,
            'Probe supports three 128-pointer pages')
    require(type(pointer) is int and 2 <= pointer <= 0xFFFFC and not pointer & 1,
            'Synthetic pointer address must be aligned')
    require(type(extension_only) is bool and type(compact) is bool, 'Invalid probe variant')
    require(not extension_only or compact, 'Extension-only helper must use shared tails')
    e = Emitter()
    e.label('probe_class')
    e.save_ccr()
    e.cmp(NATIVE_STATE_COUNT, 2)
    if extension_only:
        e.branch('cs', '.Lclass_invalid')
    else:
        e.branch('cc', '.Lclass_ext')
        e.lea(layout.native_class, 1)
        e.finish()
        e.label('.Lclass_ext')
    e.cmp(EXTENDED_STATE_COUNT, 2)
    e.branch('cc', '.Lclass_invalid')
    e.lea(layout.extension_class - NATIVE_STATE_COUNT, 1)
    e.finish()
    e.label('.Lclass_invalid')
    e.invalid()
    for name, scale in (('script', 1), ('scaled', 4)):
        prefix = '.L' + name
        tail = '.Lscript_shared' if compact else prefix
        e.label('probe_' + name)
        e.save_ccr()
        e.cmp(NATIVE_STATE_COUNT * scale, 4)
        if extension_only:
            e.branch('cs', tail + '_invalid')
        else:
            e.branch('cc', prefix + '_ext')
            e.move_script(pointer)
            e.finish()
            e.label(prefix + '_ext')
        if scale == 4:
            # Native ABI scales by four before entering; reject malformed
            # extension offsets, without adding checks to the native path.
            for bit in (0, 1):
                e.inst(0x0800, word(bit), f'btst #{bit},%d0')
                e.branch('ne', tail + '_invalid')
        for page in (0, 1):
            e.cmp((NATIVE_STATE_COUNT + (page + 1) * 128) * scale, 4)
            e.branch('cs', tail + f'_page{page}')
        e.cmp(EXTENDED_STATE_COUNT * scale, 4)
        e.branch('cc', tail + '_invalid')
        # Last page falls through in both variants, with no extra jump.
        e.label(prefix + '_page2')
        e.lea(layout.script_pages[2] - (NATIVE_STATE_COUNT + 2 * 128) * 4, 0)
        e.finish()
        if not compact:
            for page in (0, 1):
                e.label(prefix + f'_page{page}')
                e.lea(layout.script_pages[page] - (NATIVE_STATE_COUNT + page * 128) * 4, 0)
                e.finish()
            e.label(prefix + '_invalid')
            e.invalid()
    if compact:
        for page in (0, 1):
            e.label(f'.Lscript_shared_page{page}')
            e.lea(layout.script_pages[page] - (NATIVE_STATE_COUNT + page * 128) * 4, 0)
            e.finish()
        e.label('.Lscript_shared_invalid')
        e.invalid()
    code, labels, assembly = e.result()
    return Probe(code, labels, assembly, layout, pointer)


@dataclass(frozen=True)
class Trace:
    boundary: Registers
    sr: int
    clocks: int
    instructions: int
    stack_bytes: int
    trapped: bool


def execute(probe: Probe, regs: Registers, *, origin=ORIGIN, sr_high=0x2300) -> Trace:
    """Decode actual probe bytes in isolated memory. No game code is executed."""
    require(regs.pc in ABI_BY_SITE, 'Unknown synthetic call site')
    require(0 <= sr_high <= 0xFFFF and sr_high & 0xFF == 0, 'Invalid SR high byte')
    require(regs.a[7] >= 6 and regs.a[7] % 2 == 0, 'Invalid stack')
    abi = ABI_BY_SITE[regs.pc]
    label = ('probe_class' if abi.table == 'class' else
             'probe_scaled' if abi.entry_units == 4 else 'probe_script')
    stub = word(0x4EB9) + long(origin + probe.labels[label])
    end = regs.pc + len(stub)
    require(0 <= origin < origin + len(probe.code) <= 0x100000 and origin % 2 == 0,
            'Invalid synthetic code interval')
    require(end <= origin or regs.pc >= origin + len(probe.code), 'Code overlaps synthetic call')
    memory = {probe.pointer: probe.layout.native_script}
    a, d, pc, sr = list(regs.a), list(regs.d), regs.pc, sr_high | regs.ccr
    stack = {}
    clocks = steps = depth = 0

    def fetch(at, size):
        for base, content in ((regs.pc, stub), (origin, probe.code)):
            if base <= at and at + size <= base + len(content):
                return int.from_bytes(content[at - base:at - base + size], 'big')
        raise ValueError(f'Instruction fetch outside synthetic code: {at:#x}')

    def push(value, size):
        nonlocal depth
        a[7] -= size
        stack[a[7]] = (size, value)
        depth = max(depth, regs.a[7] - a[7])

    def pop(size):
        require(a[7] in stack and stack[a[7]][0] == size, 'Invalid synthetic stack access')
        _, value = stack.pop(a[7])
        a[7] += size
        return value

    trapped = False
    while pc != end:
        require(steps < 50 and pc % 2 == 0, 'Unexpected control flow')
        opcode = fetch(pc, 2)
        pc += 2
        steps += 1
        if opcode == 0x4EB9:          # JSR absolute long
            target = fetch(pc, 4)
            push(pc + 4, 4)
            pc = target
            clocks += 20
        elif opcode == 0x40E7:        # MOVE.W SR,-(SP)
            push(sr, 2)
            clocks += 14
        elif opcode in (0x0C40, 0x0C80):   # CMPI.W/L #immediate,D0
            size = 2 if opcode == 0x0C40 else 4
            imm = fetch(pc, size)
            pc += size
            mask = (1 << (size * 8)) - 1
            sign = 1 << (size * 8 - 1)
            val = d[0] & mask
            result = (val - imm) & mask
            flags = ((CCR_N if result & sign else 0) |
                     (CCR_Z if result == 0 else 0) |
                     (CCR_V if (val ^ imm) & (val ^ result) & sign else 0) |
                     (CCR_C if val < imm else 0))
            sr = (sr & ~0x0F) | flags  # X unchanged
            clocks += 8 if size == 2 else 14
        elif opcode >> 8 in (0x64, 0x65, 0x66):  # BCC/BCS/BNE.s
            condition = opcode >> 8
            offset = opcode & 255
            require(offset != 0, 'Unsupported word branch')
            taken = (not sr & CCR_C if condition == 0x64 else
                     bool(sr & CCR_C) if condition == 0x65 else not sr & CCR_Z)
            if taken:
                pc += offset if offset < 128 else offset - 256
            clocks += 10 if taken else 8
        elif opcode == 0x0800:        # BTST #bit,D0
            bit = fetch(pc, 2) & 31
            pc += 2
            sr = (sr & ~CCR_Z) | (0 if d[0] & (1 << bit) else CCR_Z)
            clocks += 10
        elif opcode in (0x41F9, 0x43F9):  # LEA abs.l,A0/A1
            a[(opcode >> 9) & 7] = fetch(pc, 4)
            pc += 4
            clocks += 12
        elif opcode == 0x2079:        # MOVEA.L (abs.l),A0
            address = fetch(pc, 4)
            require(address in memory, 'Unmapped synthetic pointer')
            a[0] = memory[address]
            pc += 4
            clocks += 20
        elif opcode == 0x4E77:        # RTR: CCR + PC, upper SR unchanged
            sr = (sr & ~0x1F) | (pop(2) & 0x1F)
            pc = pop(4)
            clocks += 20
        elif opcode == 0x44DF:        # MOVE.W (SP)+,CCR
            sr = (sr & ~0x1F) | (pop(2) & 0x1F)
            clocks += 16
        elif opcode == 0x4AFC:        # ILLEGAL diagnostic stop (no exception timing)
            trapped = True
            break
        else:
            raise ValueError(f'Unsupported instruction {opcode:#06x}')
    if not trapped:
        require(not stack and a[7] == regs.a[7], 'Stack not restored')
    boundary = Registers(tuple(d), tuple(a), sr & 0x1F, pc)
    return Trace(boundary, sr, clocks, steps, depth, trapped)


def fixture(abi, index, ccr):
    d0 = index * abi.entry_units
    if abi.table == 'class':
        d0 |= 0xABCD0000  # high word deliberately live
    return Registers((d0, 1, 2, 3, 4, 5, 6, 7),
                     (0x111000, 0x112000, 0x113000, 0x114000, 0x115000,
                      0x116000, 0x117000, STACK), ccr, abi.site)


def qualify():
    probe = build_probe()
    reference = build_probe(compact=False)
    require(len(probe.code) < len(reference.code), 'Compact helper must reduce size')
    stats = []
    for abi in ABIS:
        native, extension, max_stack = set(), set(), 0
        for index in range(EXTENDED_STATE_COUNT):
            regs = fixture(abi, index, index & 31)
            actual = execute(probe, regs)
            reference_actual = execute(reference, regs)
            require(actual == reference_actual,
                    f'Compact/reference trace mismatch {abi.site:#x}/{index:#x}')
            expected = evaluate_reader(LAYOUT, regs).base_boundary
            require(not actual.trapped and actual.boundary == expected and
                    actual.sr == (0x2300 | regs.ccr),
                    f'Base boundary mismatch {abi.site:#x}/{index:#x}')
            costs = native if index < NATIVE_STATE_COUNT else extension
            costs.add(actual.clocks)
            max_stack = max(max_stack, actual.stack_bytes)
        stats.append({'site': hex(abi.site), 'mode': abi.index_mode,
                      'baseline_clocks': BASELINE[abi.table],
                      'native_probe_clocks': sorted(native),
                      'native_added_clocks': sorted(x - BASELINE[abi.table] for x in native),
                      'extension_probe_clocks': sorted(extension),
                      'max_extra_stack_bytes': max_stack})
    return {'status': 'ROM_FREE_MACHINE_WORD_PROBE_ONLY',
            'helper_bytes': len(probe.code), 'helper_sha256': hashlib.sha256(probe.code).hexdigest(),
            'reference_helper_bytes': len(reference.code),
            'reference_helper_sha256': hashlib.sha256(reference.code).hexdigest(),
            'helper_bytes_saved': len(reference.code) - len(probe.code),
            'identical_reference_traces': EXTENDED_STATE_COUNT * len(ABIS),
            'nominal_cycle_delta_vs_reference': 0,
            'valid_index_reader_combinations': EXTENDED_STATE_COUNT * len(ABIS),
            'reader_costs': stats, 'native_timing_neutral': False,
            'rom_written': False, 'mame_run': False, 'activation_allowed': False,
            'limitations': ['Restricted instruction decoder, not a full CPU or hardware emulator.',
                            'Clocks are nominal 68000 instruction timing; no bus waits, interrupt or raster timing modeled.',
                            'Synthetic addresses, no proven allocation or actual hooks.',
                            'Malformed extension indices trap only in diagnostic code.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, help='Write a new JSON timing report')
    parser.add_argument('--assembly', type=Path, help='Write the original synthetic helper assembly')
    parser.add_argument('--llvm-check', action='store_true', help='Compare independently assembled LLVM-19 bytes')
    args = parser.parse_args()
    if args.assembly:
        with args.assembly.open('x') as out:
            out.write(build_probe().assembly)
    result = qualify()
    if args.llvm_check:
        from m68k_llvm import assemble
        probe = build_probe()
        entries = ('probe_class', 'probe_script', 'probe_scaled')
        independent = assemble(probe.assembly, required_symbols=entries)
        require(independent.code == probe.code and all(
            independent.symbols[name] == probe.labels[name] for name in entries),
            'Independent LLVM assembly mismatch')
        reference = build_probe(compact=False)
        independent_reference = assemble(reference.assembly, required_symbols=entries)
        require(independent_reference.code == reference.code and all(
            independent_reference.symbols[name] == reference.labels[name] for name in entries),
            'Independent reference LLVM assembly mismatch')
        result['independent_llvm19_assembly'] = 'PASS'
        result['reference_llvm19_assembly'] = 'PASS'
        result['entry_offsets'] = {name: probe.labels[name] for name in entries}
    report = json.dumps(result, indent=2) + '\n'
    if args.report:
        with args.report.open('x') as out:
            out.write(report)
    else:
        print(report, end='')


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Run original state-reader machine code on MAME's emulated Neo Geo 68000.

Only an original synthetic diagnostic cartridge is generated. The user's
BIOS is an external emulator input. No game ROM, fighter resource, patch,
production allocation, gameplay or physical-hardware timing is created or
qualified by this tool.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'build'))
from fighter_contract import NATIVE_STATE_COUNT, EXTENDED_STATE_COUNT
from state_reader_model import ABIS, FragmentedLayout, evaluate_reader
from state_reader_probe import build_probe, fixture
from hardware_fixture import _program, _word_swap

CARTRIDGE = 'whprdiag'
ENTRY = 0x1000
MAIL = 0x10F000
STACK = 0x10FFF0
COMPACT = 0xA0000
REFERENCE = 0xA0200
EXTENSION_ONLY = 0xA0400
POINTER = 0x9B000
LAYOUT = FragmentedLayout(0x90000, 0x92000, 0x9A000, (0x9A200, 0x9A400, 0x9A600))
TABLE = 0x10000
RECORD = struct.Struct('>IIIIHH')  # D0, base, effective, payload, incoming SR, continuation SR
BOUNDARIES = (0, NATIVE_STATE_COUNT - 1, NATIVE_STATE_COUNT,
              NATIVE_STATE_COUNT + 127, NATIVE_STATE_COUNT + 128,
              NATIVE_STATE_COUNT + 255, NATIVE_STATE_COUNT + 256, EXTENDED_STATE_COUNT - 1)
# Distinct machine-code and continuation families, not eight physical sites.
FAMILIES = (ABIS[0], ABIS[2], ABIS[4], ABIS[6])
PASS = 0x50415353
FAIL = 0x4641494C
GROUP_COUNT = 16  # 4 compact, 4 reference, 4 direct-native, 4 extension-only
D_SENTINELS = {r: 0xD0000000 | (r * 0x01010101) for r in range(1, 7)}
A_SENTINELS = {r: 0x00E10000 + r * 0x100 for r in range(6)}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def payload(abi, index):
    # Synthetic distinct data, never executed as scripts or copied from game.
    return (index * 37 + 19) & 0xFF if abi.table == 'class' else 0xC0000000 | index * 2


def records(abi, *, extension_only=False):
    start = NATIVE_STATE_COUNT if extension_only else 0
    cases = [(i, i & 31) for i in range(start, EXTENDED_STATE_COUNT)]
    cases += [(i, ccr) for i in BOUNDARIES if i >= start for ccr in range(32)]
    result = bytearray()
    for index, ccr in cases:
        regs = fixture(abi, index, ccr)
        expectation = evaluate_reader(LAYOUT, regs)
        result += RECORD.pack(regs.d[0], expectation.base_boundary.a[abi.target],
                              expectation.effective_address, payload(abi, index),
                              0x2700 | ccr, 0x2700 | expectation.address_ccr)
    return bytes(result), len(cases)


def build_tables(program, negative=False):
    """Install original synthetic data and expected test records in fixed ROM."""
    for index in range(EXTENDED_STATE_COUNT):
        for abi in (FAMILIES[0], FAMILIES[1]):
            width = abi.stride
            address = LAYOUT.base(abi, index) + index * width
            program[address:address + width] = payload(abi, index).to_bytes(width, 'big')
    struct.pack_into('>I', program, POINTER, LAYOUT.native_script)
    offsets = {}
    cursor = TABLE
    # Unscaled script records are identical for LSL.W and ADD.L; reuse data.
    for abi in FAMILIES[:3]:
        data, count = records(abi)
        require(cursor + len(data) <= LAYOUT.native_class, 'test case table overlaps data')
        offsets[abi.index_mode] = (cursor, count)
        program[cursor:cursor + len(data)] = data
        cursor += len(data)
    offsets['add_long'] = offsets['lsl_word']
    for abi in FAMILIES[:3]:
        data, count = records(abi, extension_only=True)
        require(cursor + len(data) <= LAYOUT.native_class, 'extension case table overlaps data')
        offsets['extension_' + abi.index_mode] = (cursor, count)
        program[cursor:cursor + len(data)] = data
        cursor += len(data)
    offsets['extension_add_long'] = offsets['extension_lsl_word']
    if negative:
        # Deliberately wrong expected base in the very first class read.
        first = offsets['word_index'][0]
        expected = struct.unpack_from('>I', program, first + 4)[0]
        struct.pack_into('>I', program, first + 4, expected + 2)
    return offsets


def groups(offsets, compact, reference, extension_probe):
    result = []
    for version, probe, origin in (('compact', compact, COMPACT), ('reference', reference, REFERENCE),
                                    ('direct_native', None, None), ('extension_only', extension_probe, EXTENSION_ONLY)):
        for abi in FAMILIES:
            table, count = offsets[('extension_' if version == 'extension_only' else '') + abi.index_mode]
            if probe is None:
                count = NATIVE_STATE_COUNT
                instruction = (f'lea 0x{LAYOUT.native_class:x},%a1' if abi.table == 'class'
                               else f'movea.l 0x{POINTER:x},%a0')
            else:
                label = ('probe_class' if abi.table == 'class' else 'probe_scaled'
                         if abi.entry_units == 4 else 'probe_script')
                instruction = f'jsr 0x{origin + probe.labels[label]:x}'
            result.append((version, abi, table, count, instruction))
    return result


def assembly(group_list):
    """Original self-checking MC68000 runner; each case executes on the CPU."""
    lines = ['.text', '.globl _start', '_start:', 'move.w #0x2700,%sr',
             f'movea.l #0x{STACK:x},%sp', 'move.b #0,0x3a0013',
             'move.w #0,0x3c0006', 'move.w #7,0x3c000c', 'move.b #0,0x300001',
             f'lea 0x{MAIL:x},%a0', 'moveq #31,%d0', 'clear_mail:',
             'clr.l (%a0)+', 'dbra %d0,clear_mail', f'move.l #0x52554e31,0x{MAIL:x}']
    failure_labels = {}
    def check(code, name):
        failure_labels[name] = code
        lines.append('bne.w fail_' + name)
    for n, (version, abi, table, count, instruction) in enumerate(group_list, 1):
        target = abi.target
        lines += [f'move.l #{n},0x{MAIL+8:x}', f'movea.l #0x{table:x},%a6',
                  f'move.l #{count-1},%d7', f'group_{n}:',
                  f'move.l %a6,0x{MAIL+0x20:x}', f'move.l %d7,0x{MAIL+0x24:x}',
                  'move.l (%a6),%d0', f'move.l %d0,0x{MAIL+0x10:x}']
        lines += [f'move.l #0x{value:x},%d{r}' for r, value in D_SENTINELS.items()]
        lines += [f'movea.l #0x{value:x},%a{r}' for r, value in A_SENTINELS.items()]
        lines += ['move.w 16(%a6),%sr', f'group_{n}_enter:', instruction,
                  f'group_{n}_leave:', f'move.w %sr,0x{MAIL+0x14:x}', f'move.l %a{target},0x{MAIL+0x18:x}',
                  f'cmpa.l 0x{MAIL+0x20:x},%a6']
        check(1, 'a6')
        lines += [f'cmp.l 0x{MAIL+0x24:x},%d7']; check(2, 'd7')
        lines += [f'cmpa.l #0x{STACK:x},%sp']; check(3, 'sp')
        lines += ['cmp.l (%a6),%d0']; check(4, 'd0')
        for r, value in D_SENTINELS.items():
            lines += [f'cmpi.l #0x{value:x},%d{r}']; check(10 + r, 'd' + str(r))
        for r, value in A_SENTINELS.items():
            lines += [f'cmpa.l 4(%a6),%a{r}' if r == target else f'cmpa.l #0x{value:x},%a{r}']
            check(20 + r, 'a' + str(r))
        lines += ['move.w 16(%a6),%d1', f'cmp.w 0x{MAIL+0x14:x},%d1']; check(30, 'sr')
        # Exercise the actual distinct index arithmetic and data read after
        # the boundary. Restore the original SR (the checks above used CCR).
        lines += ['move.w 16(%a6),%sr']
        if abi.index_mode == 'lsl_word':
            lines += ['lsl.w #2,%d0']
        elif abi.index_mode == 'add_long':
            lines += ['add.l %d0,%d0', 'add.l %d0,%d0']
        lines += [f'adda.{"w" if abi.table == "class" else "l"} %d0,%a{target}',
                  f'move.w %sr,0x{MAIL+0x28:x}', f'cmpa.l 8(%a6),%a{target}']; check(31, 'effective')
        lines += ['move.w 18(%a6),%d1', f'cmp.w 0x{MAIL+0x28:x},%d1']; check(33, 'continuation_sr')
        lines += ['moveq #0,%d1', f'move.{"b" if abi.table == "class" else "l"} (%a{target}),%d1',
                  'cmp.l 12(%a6),%d1']; check(32, 'payload')
        lines += [f'addq.l #1,0x{MAIL+4:x}', f'addq.l #1,0x{MAIL+0x30+(n-1)*4:x}',
                  'move.b #0,0x300001', f'lea {RECORD.size}(%a6),%a6', f'dbra %d7,group_{n}']
    lines += [f'move.l #0x{PASS:x},0x{MAIL:x}', 'bra.w idle']
    for name, code in failure_labels.items():
        lines += [f'fail_{name}:', f'move.l #{code},0x{MAIL+0xc:x}', 'bra.w failure']
    lines += ['failure:', f'move.l #0x{FAIL:x},0x{MAIL:x}', 'idle:',
              'move.b #0,0x300001', 'bra.s idle']
    return '\n'.join(lines) + '\n'


def assemble(source, binutils):
    """GNU binutils m68k assembler; ensure .text needs no link-time relocation."""
    with tempfile.TemporaryDirectory(prefix='roster-m68k-') as tmp:
        path = Path(tmp)
        asm, obj, raw = path / 'test.s', path / 'test.o', path / 'test.bin'
        asm.write_text(source)
        subprocess.run([binutils + 'as', '-m68000', '-o', str(obj), str(asm)], check=True)
        relocs = subprocess.check_output([binutils + 'objdump', '-r', str(obj)], text=True)
        require('RELOCATION RECORDS' not in relocs, 'test runner contains unresolved relocation')
        subprocess.run([binutils + 'objcopy', '-O', 'binary', '-j', '.text', str(obj), str(raw)], check=True)
        symbols = subprocess.check_output([binutils + 'nm', '-n', str(obj)], text=True)
        labels = {}
        for line in symbols.splitlines():
            words = line.split()
            if len(words) == 3 and words[2].startswith('group_'):
                labels[words[2]] = int(words[0], 16)
        return raw.read_bytes(), labels


def write_cartridge(output, program, *, sprites=None):
    """Build a deterministic software-list ZIP, with only original/blank data."""
    import zlib
    from zipfile import ZipInfo
    if sprites is None:
        sprites = bytes(0x100000)
    require(isinstance(sprites, bytes) and 0 < len(sprites) <= 0x2000000
            and len(sprites) % 128 == 0, "invalid synthetic sprite data")
    parts = {'diag-p.bin': _word_swap(program), 'diag-s.bin': bytes(0x20000),
             'diag-m.bin': bytes.fromhex('f3 76 18 fd') + bytes(0x10000 - 4),
             'diag-va.bin': bytes(0x80000), 'diag-vb.bin': bytes(0x80000),
             'diag-c.bin': sprites}
    output.mkdir(parents=True, exist_ok=False)
    (output / 'hash').mkdir()
    (output / 'roms').mkdir()
    archive_path = output / 'roms' / (CARTRIDGE + '.zip')
    with ZipFile(archive_path, 'w', compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in parts.items():
            info = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            archive.writestr(info, data, compresslevel=9)
    areas = (('maincpu', 'diag-p.bin', ' width="16" endianness="big"', ' loadflag="load16_word_swap"'),
             ('fixed', 'diag-s.bin', '', ''), ('audiocpu', 'diag-m.bin', '', ''),
             ('ymsnd:adpcma', 'diag-va.bin', '', ''), ('ymsnd:adpcmb', 'diag-vb.bin', '', ''),
             ('sprites', 'diag-c.bin', '', ''))
    xml = ['<?xml version="1.0"?>', '<!DOCTYPE softwarelist SYSTEM "softwarelist.dtd">',
           '<softwarelist name="neogeo" description="Original synthetic roster diagnostic">',
           f'<software name="{CARTRIDGE}">', '<description>Original roster reader diagnostic</description>',
           '<year>2026</year>', '<publisher>WHPR diagnostic</publisher>',
           '<sharedfeat name="compatibility" value="MVS,AES" />',
           '<part name="cart" interface="neo_cart">', '<feature name="slot" value="rom" />']
    for area, name, attr, flag in areas:
        data = parts[name]
        xml += [f'<dataarea name="{area}" size="0x{len(data):x}"{attr}>',
                f'<rom name="{name}" size="0x{len(data):x}" offset="0x0" crc="{zlib.crc32(data):08x}" sha1="{hashlib.sha1(data).hexdigest()}"{flag} />',
                '</dataarea>']
    xml += ['</part>', '</software>', '</softwarelist>']
    (output / 'hash' / 'neogeo.xml').write_text('\n'.join(xml) + '\n')
    return sha(archive_path.read_bytes())


def build(output, binutils, negative=False):
    program = bytearray(_program())
    program[0x180:0x180+16] = b'ROSTER-DIAG-2026'
    compact = build_probe(LAYOUT, POINTER)
    reference = build_probe(LAYOUT, POINTER, compact=False)
    extension_probe = build_probe(LAYOUT, POINTER, extension_only=True)
    for origin, probe in ((COMPACT, compact), (REFERENCE, reference), (EXTENSION_ONLY, extension_probe)):
        program[origin:origin+len(probe.code)] = probe.code
    cases = build_tables(program, negative)
    group_list = groups(cases, compact, reference, extension_probe)
    source = assembly(group_list)
    runner, symbols = assemble(source, binutils)
    require(ENTRY + len(runner) < TABLE, 'runner overlaps case records')
    program[ENTRY:ENTRY+len(runner)] = runner
    zip_hash = write_cartridge(output, program)
    (output / 'runner.s').write_text(source)
    return {'fixture_sha256': zip_hash, 'program_sha256': sha(program),
            'compact_helper_sha256': sha(compact.code), 'reference_helper_sha256': sha(reference.code),
            'extension_helper_sha256': sha(extension_probe.code), 'extension_helper_bytes': len(extension_probe.code),
            'runner_sha256': sha(runner), 'negative_control': negative,
            'timing_points': timing_points(group_list, symbols),
            'groups': [{'group': n, 'variant': variant, 'abi': abi.index_mode, 'cases': count}
                       for n, (variant, abi, _, count, _) in enumerate(group_list, 1)],
            'expected_cases': sum(g[3] for g in group_list)}


def guard_cases(probe):
    """Four malformed/native inputs per distinct continuation family."""
    result = []
    for abi in FAMILIES:
        scale = abi.entry_units
        first = NATIVE_STATE_COUNT * scale
        last = EXTENDED_STATE_COUNT * scale
        if abi.table == 'class':
            words = (0xABCD0000, 0xABCD0000 | (NATIVE_STATE_COUNT - 1), last, 0xFFFF)
            label, invalid = 'probe_class', '.Lclass_invalid'
        else:
            words = (0, first - scale, last, first + 1 if scale == 4 else 0x10000)
            label = 'probe_scaled' if scale == 4 else 'probe_script'
            invalid = '.Lscript_shared_invalid'
        for word in words:
            result.append((abi, word, EXTENSION_ONLY + probe.labels[label],
                           EXTENSION_ONLY + probe.labels[invalid] + 2))  # ILLEGAL after restore CCR
    return result


def guard_assembly(cases):
    """The CPU must take the actual vector-4 exception and recover safely."""
    lines = ['.text', '.globl _start', '_start:', 'move.w #0x2700,%sr',
             f'movea.l #0x{STACK:x},%sp', 'move.b #0,0x3a0013',
             'move.w #0,0x3c0006', 'move.w #7,0x3c000c', 'move.b #0,0x300001',
             f'lea 0x{MAIL:x},%a0', 'moveq #31,%d0', 'guard_clear:',
             'clr.l (%a0)+', 'dbra %d0,guard_clear', f'move.l #0x52554e31,0x{MAIL:x}']
    for n, (_, d0, entry, illegal_pc) in enumerate(cases, 1):
        sr = 0x2700 | n
        lines += [f'move.l #{n},0x{MAIL+8:x}', f'move.l #0x{d0:x},%d0',
                  f'move.l %d0,0x{MAIL+0x10:x}', f'lea group_{n}_resume(%pc),%a0',
                  f'move.l %a0,0x{MAIL+0x70:x}', f'move.w #0x{sr:x},0x{MAIL+0x74:x}',
                  f'move.l #0x{illegal_pc:x},0x{MAIL+0x78:x}', f'move.w #0x{sr:x},%sr',
                  f'jsr 0x{entry:x}', 'bra.w guard_returned', f'group_{n}_resume:',
                  f'move.w %sr,0x{MAIL+0x14:x}', f'cmpa.l #0x{STACK-4:x},%sp',
                  'bne.w guard_stack', f'move.w 0x{MAIL+0x14:x},%d1',
                  f'cmp.w 0x{MAIL+0x74:x},%d1', 'bne.w guard_sr', 'addq.l #4,%sp',
                  f'addq.l #1,0x{MAIL+4:x}', f'addq.l #1,0x{MAIL+0x30+(n-1)*4:x}',
                  'move.b #0,0x300001']
    lines += [f'move.l #0x{PASS:x},0x{MAIL:x}', 'bra.w guard_idle', 'group_guard_handler:',
              f'cmpa.l #0x{STACK-10:x},%sp', 'bne.w guard_stack', 'move.w (%sp),%d1',
              f'cmp.w 0x{MAIL+0x74:x},%d1', 'bne.w guard_sr', 'move.l 2(%sp),%d2',
              f'move.l %d2,0x{MAIL+0x18:x}', f'cmp.l 0x{MAIL+0x78:x},%d2', 'bne.w guard_pc',
              f'move.l 0x{MAIL+0x70:x},2(%sp)', 'rte']
    for name, code in (('returned', 40), ('stack', 41), ('sr', 42), ('pc', 43)):
        lines += [f'guard_{name}:', f'move.l #{code},0x{MAIL+0xc:x}', 'bra.w guard_fail']
    lines += ['guard_fail:', f'move.l #0x{FAIL:x},0x{MAIL:x}', 'guard_idle:',
              'move.b #0,0x300001', 'bra.s guard_idle']
    return '\n'.join(lines) + '\n'


def build_guard(output, binutils):
    program = bytearray(_program())
    program[0x180:0x180+16] = b'ROSTER-DIAG-2026'
    probe = build_probe(LAYOUT, POINTER, extension_only=True)
    program[EXTENSION_ONLY:EXTENSION_ONLY+len(probe.code)] = probe.code
    cases = guard_cases(probe)
    source = guard_assembly(cases)
    runner, symbols = assemble(source, binutils)
    require(ENTRY + len(runner) < TABLE, 'guard runner overlaps reserved case records')
    program[ENTRY:ENTRY+len(runner)] = runner
    struct.pack_into('>I', program, 4*4, ENTRY + symbols['group_guard_handler'])
    zip_hash = write_cartridge(output, program)
    (output / 'runner.s').write_text(source)
    return {'fixture_sha256': zip_hash, 'program_sha256': sha(program),
            'extension_helper_sha256': sha(probe.code), 'extension_helper_bytes': len(probe.code),
            'runner_sha256': sha(runner), 'negative_control': False, 'guard_control': True,
            'groups': [{'group': n, 'variant': 'extension_only_reject', 'abi': abi.index_mode,
                        'd0': d0, 'expected_illegal_pc': pc, 'cases': 1}
                       for n, (abi, d0, _, pc) in enumerate(cases, 1)], 'expected_cases': len(cases)}


def timing_points(group_list, symbols):
    result = []
    for n, (version, _, table, _, _) in enumerate(group_list, 1):
        samples = [('extension', table)] if version == 'extension_only' else [('native', table)]
        if version in ('compact', 'reference'):
            samples.append(('extension', table + NATIVE_STATE_COUNT * RECORD.size))
        for kind, record in samples:
            result.append({'sample': n + (100 if kind == 'extension' else 0), 'group': n, 'kind': kind,
                           'enter': ENTRY + symbols[f'group_{n}_enter'],
                           'leave': ENTRY + symbols[f'group_{n}_leave'], 'first_record': record})
    return result


def run_mame(mame, profile, directory, bios, timeout, timing_points=None):
    system, bios_name = profile.split(':', 1)
    # A closed rompath containing only original diagnostic and user's BIOS.
    source = bios / (system + '.zip')
    require(source.is_file(), f'missing {system}.zip in external BIOS directory')
    target = directory / 'roms' / source.name
    shutil.copyfile(source, target)
    cmd = [mame, system, '-bios', bios_name,
           *(['-cart', CARTRIDGE] if system == 'aes' else [CARTRIDGE]),
           '-rompath', str(directory / 'roms'), '-hashpath', str(directory / 'hash'),
           '-noreadconfig', '-noautosave', '-skip_gameinfo', '-video', 'none', '-sound', 'none',
           '-nothrottle', '-autoboot_delay', '0', '-seconds_to_run', '45',
           '-autoboot_script', str(Path(__file__).with_name('roster_emulator_bench.lua').resolve())]
    env = dict(os.environ)
    env.pop('WHPR_ROSTER_TIMING', None)
    if timing_points:
        points_path = directory / 'timing.txt'
        points_path.write_text(''.join(f"{p['sample']} {p['enter']:X} {p['leave']:X} {p['first_record']:X}\n" for p in timing_points))
        env['WHPR_ROSTER_TIMING'] = str(points_path)
        cmd += ['-debug', '-debugger', 'none']
    with tempfile.TemporaryDirectory(prefix='roster-mame-run-') as cwd:
        outcome = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 text=True, timeout=timeout, check=False, env=env)
    (directory / 'mame.log').write_text(outcome.stdout)
    records = [line for line in outcome.stdout.splitlines() if line.startswith('ROSTER_RESULT ')]
    require(outcome.returncode == 0 and len(records) == 1,
            f'MAME did not return a single result: rc={outcome.returncode}\n{outcome.stdout[-3000:]}')
    result = json.loads(records[0].removeprefix('ROSTER_RESULT '))
    if timing_points:
        samples = {}
        for line in outcome.stdout.splitlines():
            if not line.startswith('ROSTER_CYCLE '):
                continue
            _, group, phase, value = line.split()
            key = (int(group), phase)
            require(key not in samples and phase in ('E', 'L'), 'duplicate or invalid cycle marker')
            samples[key] = int(value, 16)
        require(len(samples) == 2 * len(timing_points), 'missing MAME cycle markers')
        timings = []
        for point in timing_points:
            sample = point['sample']
            start, end = samples[sample, 'E'], samples[sample, 'L']
            require(end > start, 'invalid MAME cycle interval')
            timings.append({'group': point['group'], 'kind': point['kind'],
                            'enter_totalcycles': start, 'leave_totalcycles': end,
                            'first_case_cycles': end - start})
        result['cycle_samples'] = timings
    return {'profile': profile, 'bios_sha256': sha(target.read_bytes()), **result}


def qualify_result(manifest, record):
    if manifest['negative_control']:
        require(record['magic'] == FAIL and record['group'] == 1 and record['failure'] == 21
                and record['completed'] == 0 and record['group_counts'] == [0] * GROUP_COUNT,
                'negative control did not detect the expected first A1 mismatch')
    else:
        require(record['magic'] == PASS and record['failure'] == 0 and record['group'] == GROUP_COUNT
                and record['completed'] == manifest['expected_cases']
                and record['group_counts'] == [g['cases'] for g in manifest['groups']],
                'CPU diagnostic did not complete every group')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mame', required=True)
    parser.add_argument('--binutils-prefix', default='m68k-linux-gnu-')
    parser.add_argument('--bios-dir', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--profile', action='append', choices=('aes:unibios40', 'neogeo:euro'))
    parser.add_argument('--timeout', type=int, default=180)
    parser.add_argument('--timing', action='store_true', help='Measure first native reader per group using MAME totalcycles breakpoints')
    args = parser.parse_args()
    profiles = args.profile or ['aes:unibios40', 'neogeo:euro']
    mame = str(Path(args.mame).resolve()) if '/' in args.mame else args.mame
    bios = args.bios_dir.resolve()
    root = args.out.resolve()
    root.mkdir(parents=True, exist_ok=False)
    version = subprocess.check_output([mame, '-help'], text=True).splitlines()[0]
    assembler_version = subprocess.check_output([args.binutils_prefix + 'as', '--version'], text=True).splitlines()[0]
    report = {'status': 'PASS_ORIGINAL_SYNTHETIC_68000_ONLY', 'emulator': version, 'assembler': assembler_version,
              'profiles': [], 'production_rom_written': False, 'gameplay_tested': False,
              'actual_game_dispatch_tested': False, 'synthetic_reader_cycles_measured': args.timing,
              'gameplay_timing_measured': False,
              'activation_allowed': False}
    for profile in profiles:
        for negative in (False, True):
            path = root / (profile.replace(':', '-') + ('-negative' if negative else '-positive'))
            manifest = build(path, args.binutils_prefix, negative)
            result = run_mame(mame, profile, path, bios, args.timeout,
                              manifest['timing_points'] if args.timing and not negative else None)
            qualify_result(manifest, result)
            if args.timing and not negative:
                native = [sample['first_case_cycles'] for sample in result['cycle_samples'] if sample['kind'] == 'native']
                extension = [sample['first_case_cycles'] for sample in result['cycle_samples'] if sample['kind'] == 'extension']
                require(len(native) == len(extension) == 12, 'incomplete timing families')
                require(native[:4] == native[4:8], 'compact/reference MAME native cycle mismatch')
                require(extension[:4] == extension[4:8], 'compact/reference MAME extension cycle mismatch')
                require(extension[8:] == [v - 2 for v in extension[:4]], 'extension-only cycle improvement mismatch')
                result['helper_overhead_vs_direct_cycles'] = [a-b for a,b in zip(native[:4], native[8:12])]
                result['extension_only_delta_vs_shared_cycles'] = [a-b for a,b in zip(extension[8:], extension[:4])]
            report['profiles'].append({**manifest, **result})
            print(profile, 'negative control' if negative else 'positive', result['completed'], 'PASS', flush=True)
        path = root / (profile.replace(':', '-') + '-guard')
        guard = build_guard(path, args.binutils_prefix)
        result = run_mame(mame, profile, path, bios, args.timeout)
        qualify_result(guard, result)
        report['profiles'].append({**guard, **result})
        print(profile, 'extension guard', result['completed'], 'PASS', flush=True)
    (root / 'report.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()

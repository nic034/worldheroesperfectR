#!/usr/bin/env python3
"""Optional LLVM-19 assembler for original 68000 helper probes.

Uses libLLVM's M68k backend, with no GNU cross-toolchain or Python package
dependency. The backend runs in a subprocess because LLVM may terminate the
process on invalid assembly. This is *not* CPU emulation, nor a guarantee that
all LLVM encodings comply with the 68000 ISA (notably LLVM 19 misassembles
MOVE.W SR,-(SP); express that instruction as .short 0x40e7 and check bytes).
Only self-contained, relocation-free .text and its symbol offsets are returned.
"""
from __future__ import annotations

import ctypes as C
import ctypes.util
from dataclasses import dataclass
from pathlib import Path
import struct
import subprocess
import sys


class AssemblerError(ValueError):
    """The optional assembler or ELF validation failed."""


@dataclass(frozen=True)
class Assembly:
    code: bytes
    symbols: dict[str, int]


def _bounded(data: bytes, start: int, size: int) -> bytes:
    if start < 0 or size < 0 or start + size > len(data):
        raise AssemblerError("ELF data outside file")
    return data[start:start + size]


def _string(table: bytes, offset: int) -> str:
    terminator = table.find(b"\0", offset)
    if not 0 <= offset < len(table) or terminator < 0:
        raise AssemblerError("invalid ELF string")
    try:
        return table[offset:terminator].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AssemblerError("invalid ELF symbol/section name") from exc


def parse_elf(data: bytes) -> Assembly:
    """Extract the single .text section from a relocatable ELF32/BE/m68k."""
    if len(data) < 52 or data[:7] != b"\x7fELF\x01\x02\x01":
        raise AssemblerError("not ELF32 big endian")
    (kind, machine, version, _entry, _phoff, shoff, _flags, ehsize,
     phentsize, phnum, shentsize, shnum, shstrndx) = struct.unpack_from(
        ">HHIIIIIHHHHHH", data, 16)
    if (kind, machine, version, ehsize, phnum, shentsize) != (1, 4, 1, 52, 0, 40):
        raise AssemblerError("not relocatable Motorola 68000 ELF")
    if shnum == 0 or not 0 < shstrndx < shnum:
        raise AssemblerError("invalid ELF section table")
    section_bytes = _bounded(data, shoff, shentsize * shnum)
    sections = list(struct.iter_unpack(">IIIIIIIIII", section_bytes))

    def section_data(index: int) -> bytes:
        if index < 0 or index >= len(sections):
            raise AssemblerError("invalid ELF section index")
        sect = sections[index]
        # SHT_NOBITS has no file payload.
        if sect[1] == 8:
            raise AssemblerError("NOBITS section has no file data")
        return _bounded(data, sect[4], sect[5])

    if sections[shstrndx][1] != 3:
        raise AssemblerError("invalid ELF section string table")
    strings = section_data(shstrndx)
    names = [_string(strings, sect[0]) for sect in sections]
    text_indices = [i for i, name in enumerate(names) if name == ".text"]
    if len(text_indices) != 1:
        raise AssemblerError("expected exactly one .text section")
    text_index = text_indices[0]
    text = sections[text_index]
    # SHT_PROGBITS, SHF_ALLOC | SHF_EXECINSTR; no writable code.
    if text[1] != 1 or text[2] != 6 or text[3] != 0:
        raise AssemblerError("unexpected .text flags or type")
    code = section_data(text_index)
    if not code or len(code) % 2:
        raise AssemblerError(".text must contain whole 68000 words")
    for index, sect in enumerate(sections):
        if sect[1] in (4, 9) and sect[5]:
            raise AssemblerError("assembly requires relocation: " + names[index])
        if index != text_index and sect[2] & 2 and sect[5]:
            raise AssemblerError("assembly depends on another allocated section: " + names[index])

    symbols: dict[str, int] = {}
    for index, sect in enumerate(sections):
        if sect[1] != 2:  # SHT_SYMTAB
            continue
        if sect[9] != 16 or sect[5] % 16 or not 0 < sect[6] < shnum or sections[sect[6]][1] != 3:
            raise AssemblerError("invalid ELF symbol table")
        sym_strings = section_data(sect[6])
        for name_index, value, size, info, _other, shndx in struct.iter_unpack(
            ">IIIBBH", section_data(index)
        ):
            if not name_index:
                continue
            name = _string(sym_strings, name_index)
            if shndx == 0:
                raise AssemblerError("undefined ELF symbol: " + name)
            if shndx != text_index:
                continue
            if value > len(code) or size > len(code) - value:
                raise AssemblerError("symbol outside .text: " + name)
            if name in symbols and symbols[name] != value:
                raise AssemblerError("duplicate symbol: " + name)
            symbols[name] = value
    return Assembly(code, symbols)


def assemble(source: str, *, required_symbols=(), timeout: float = 30) -> Assembly:
    """Assemble inline Motorola syntax; labels resolved within .text only.

    Accepts a source string, not a filepath. Use 'move.l addr,%aN' for MOVEA.L.
    Use local (e.g. .Ldone) branches for branch relaxations without relocations.
    Check known-sensitive encodings against ISA bytes before trusting results.
    """
    if not isinstance(source, str) or not source.strip() or "\0" in source:
        raise AssemblerError("expected nonempty text assembly")
    proc = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--worker"],
        input=source.encode("utf-8"), stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, timeout=timeout, check=False,
    )
    if proc.returncode:
        raise AssemblerError(
            f"LLVM assembler failed ({proc.returncode}): "
            + proc.stderr.decode("utf-8", "replace").strip()
        )
    # Diagnostics on successful return may include a bad CPU or unknown option.
    if proc.stderr.strip():
        raise AssemblerError("LLVM diagnostic: " + proc.stderr.decode("utf-8", "replace").strip())
    result = parse_elf(proc.stdout)
    for symbol in required_symbols:
        if symbol not in result.symbols:
            raise AssemblerError("missing .text symbol: " + symbol)
    return result


def _worker(source: bytes) -> bytes:
    names = (ctypes.util.find_library("LLVM-19"), "libLLVM.so.19.1", "libLLVM-19.so.1")
    llvm = None
    for name in names:
        if not name:
            continue
        try:
            llvm = C.CDLL(name)
            break
        except OSError:
            pass
    if llvm is None:
        raise AssemblerError("optional libLLVM 19 with M68k backend unavailable")
    P, I, B, S = C.c_void_p, C.c_int, C.c_char_p, C.c_size_t

    def fn(name, ret, *args):
        f = getattr(llvm, name)
        f.restype, f.argtypes = ret, list(args)
        return f

    try:
        initializers = [fn("LLVMInitializeM68k" + suffix, None)
                        for suffix in ("TargetInfo", "Target", "TargetMC", "AsmParser", "AsmPrinter")]
    except AttributeError as exc:
        raise AssemblerError("optional libLLVM 19 with M68k backend unavailable") from exc
    for initialize in initializers:
        initialize()
    triple = b"m68k-unknown-elf"
    target, err = P(), P()
    if fn("LLVMGetTargetFromTriple", I, B, C.POINTER(P), C.POINTER(P))(
        triple, C.byref(target), C.byref(err)
    ):
        raise AssemblerError(C.string_at(err.value).decode() if err.value else "no M68k target")
    tm = fn("LLVMCreateTargetMachine", P, P, B, B, B, I, I, I)(
        target, triple, b"M68000", b"", 0, 0, 0
    )
    if not tm:
        raise AssemblerError("could not initialize M68000 target machine")
    module = fn("LLVMModuleCreateWithName", P, B)(b"m68k_probe")
    if not module:
        raise AssemblerError("could not initialize LLVM module")
    f = fn("LLVMSetTarget", None, P, B)
    f(module, triple)
    fn("LLVMSetModuleInlineAsm2", None, P, B, S)(module, source, len(source))
    output, err = P(), P()
    if fn("LLVMTargetMachineEmitToMemoryBuffer", I, P, P, I, C.POINTER(P), C.POINTER(P))(
        tm, module, 1, C.byref(err), C.byref(output)
    ):
        raise AssemblerError(C.string_at(err.value).decode() if err.value else "no ELF emitted")
    address = fn("LLVMGetBufferStart", P, P)(output)
    size = fn("LLVMGetBufferSize", S, P)(output)
    if not address or not size:
        raise AssemblerError("empty ELF")
    # Process-local allocations are reclaimed when the isolated worker exits.
    return C.string_at(address, size)


if __name__ == "__main__":
    if sys.argv[1:] != ["--worker"]:
        raise SystemExit("Import assemble(source) from m68k_llvm; internal worker only")
    try:
        sys.stdout.buffer.write(_worker(sys.stdin.buffer.read()))
    except (AssemblerError, AttributeError) as exc:
        raise SystemExit(str(exc))

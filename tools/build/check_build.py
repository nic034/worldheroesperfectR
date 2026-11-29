"""Contrôle des entrées et du set décrit par la softlist du projet."""

import argparse
import importlib
import shutil
import struct
import sys
import xml.etree.ElementTree as ET
import zlib
from collections import Counter
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from vram import load_replay


def rom_sizes(softlist):
    sizes = {}
    for area in ET.parse(softlist).findall("./software[@name='whpdm']/part/dataarea"):
        name = None
        for rom in area.findall("rom"):
            size = int(rom.attrib["size"], 0)
            if rom.get("loadflag") == "continue":
                sizes[name] += size
            elif rom.get("name"):
                name = rom.attrib["name"]
                sizes[name] = size
    if not sizes:
        raise ValueError("aucune entrée ROM whpdm dans la softlist")
    return sizes


def archive_errors(path, expected):
    try:
        with ZipFile(path) as archive:
            counts = Counter(archive.namelist())
            for name, size in expected.items():
                if counts[name] == 0:
                    yield f"{path} : entrée manquante {name}"
                elif counts[name] != 1:
                    yield f"{path} : entrée en double {name}"
                elif archive.getinfo(name).file_size != size:
                    yield f"{path} : taille incorrecte de {name} (attendu {size:#x} octets)"
            bad_entry = archive.testzip()
            if bad_entry:
                yield f"{path} : CRC incorrect pour {bad_entry}"
    except (OSError, BadZipFile, RuntimeError, zlib.error) as exc:
        yield f"{path} : {exc}"


def vram_error(work):
    # enter.s lit des blocs : adresse, nombre de mots moins un, mots, puis 0xffff.
    try:
        capture = load_replay(work)
    except (OSError, ValueError) as exc:
        return str(exc)

    offset = 0
    while offset + 2 <= len(capture):
        address = struct.unpack_from(">H", capture, offset)[0]
        offset += 2
        if address == 0xFFFF:
            if offset == len(capture) and offset > 2:
                return None
            break
        if offset + 2 > len(capture):
            break
        count = struct.unpack_from(">H", capture, offset)[0] + 1
        if address + count > 0x10000:
            break
        offset += 2 + 2 * count
    return f"{work / 'env_vram.bin'} : blocs VRAM invalides ou terminateur 0xffff manquant"


def input_errors(work, sizes):
    required = {
        "wh2/057-p1.rom": 0x200000,
        "wh2/057-m1.rom": 0x20000,
        "wh2/057-s1.rom": 0x20000,
        "wh2/057-v1.rom": 0x200000,
        "wh2/057-v2.rom": 0x200000,
        "wh2_ms_pal.bin": 0x2000,
        "wh2_ms_ram.bin": 0x10000,
        "c/title_palette.bin": 32,
    }
    generated = {"dm-p2.p2", "dm-m1.m1", "dm-v4.v4"}
    original = {"090-m1.m1": 0x20000}
    for name, size in sizes.items():
        if name in generated:
            continue
        if name.startswith("wh2-c"):
            required[f"c/{name}"] = 0x200000       # entrées complètes ; l'archive reçoit des fichiers élagués (mkp.py)
        elif name.startswith("dm-c"):
            required[f"c/{name}"] = size - 0x100  # four Zeus tiles added at final packaging
        else:
            original[name] = size

    for name, size in required.items():
        path = work / name
        if not path.is_file():
            yield f"fichier manquant : {path}"
        elif path.stat().st_size != size:
            yield f"{path} : taille incorrecte (attendu {size:#x} octets)"
    yield from archive_errors(work / "whp.zip", original)

    error = vram_error(work)
    if error:
        yield error

    for executable in ("m68k-linux-gnu-as", "m68k-linux-gnu-ld",
                       "m68k-linux-gnu-objcopy", "m68k-linux-gnu-nm", "z80asm"):
        if shutil.which(executable) is None:
            yield f"outil absent du PATH : {executable}"
    try:
        importlib.import_module("capstone")
    except (ImportError, OSError) as exc:
        yield f"Capstone Python indisponible : {exc}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("inputs", "archive"))
    parser.add_argument("softlist", type=Path)
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    sizes = rom_sizes(args.softlist)
    if args.mode == "inputs":
        errors = list(input_errors(args.path, sizes))
    else:
        errors = list(archive_errors(args.path, sizes))
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Contrôle OK : {args.path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

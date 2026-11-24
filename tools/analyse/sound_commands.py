"""Inventory WH2 sound entries ignored by the current WHP R extension.

Read an original WH2 M1 dump (raw or ZIP). No ROM data is written to the repo.
A type 0x40 entry is a candidate for music porting, not a decoded sequence.
"""
import argparse
import csv
import sys
from pathlib import Path
from zipfile import ZipFile

TABLES = {"main": 0x644A, "alternate": 0x680A}
M1_SIZE = 0x20000


def read_m1(path):
    if path.suffix.lower() == ".zip":
        with ZipFile(path) as archive:
            names = [n for n in archive.namelist()
                     if Path(n).name in ("057-m1.m1", "057-m1.rom")]
            if len(names) != 1:
                raise ValueError("Expected exactly one WH2 M1 entry")
            if archive.getinfo(names[0]).file_size != M1_SIZE:
                raise ValueError("Incorrect WH2 M1 size")
            data = archive.read(names[0])
    else:
        data = path.read_bytes()
    if len(data) != M1_SIZE:
        raise ValueError("Incorrect WH2 M1 size")
    return data


def rows(data):
    if len(data) != M1_SIZE:
        raise ValueError("Incorrect WH2 M1 size")
    for table, base in TABLES.items():
        for command in range(256):
            offset = base + 4 * command
            entry = data[offset:offset + 4]
            # Exact routing in ext.asm and snd68.s, not a guess about format.
            if not 4 <= command < 0xEF:
                route = "not_prefixed_by_snd68"
            elif entry[0] == 0x40:
                route = "music_dropped"
            elif entry[0] == 0 or entry[0] & 0x80:
                route = "native_dispatch"
            else:
                route = "sample_remap_path"
            yield (table, f"0x{command:02X}", f"0x{offset:04X}",
                   f"0x{entry[0]:02X}", route)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("m1", type=Path)
    parser.add_argument("--music-only", action="store_true")
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("table", "command", "offset", "type", "route"))
    for row in rows(read_m1(args.m1)):
        if not args.music_only or row[-1] == "music_dropped":
            writer.writerow(row)


if __name__ == "__main__":
    main()

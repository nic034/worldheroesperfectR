"""Lecture big-endian des fenêtres de programme 68000."""

import os
import struct
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORK_DIR = Path(os.environ.get("WHPR_WORK_DIR", ROOT / "work"))
BUILD_DIR = Path(os.environ.get("WHPR_BUILD_DIR", WORK_DIR))


def word_swap(raw):
    swapped = bytearray(raw)
    swapped[0::2], swapped[1::2] = raw[1::2], raw[0::2]
    return bytes(swapped)


@cache
def images(tag):
    low = (BUILD_DIR / f"{tag}_lo.bin").read_bytes()
    high = (BUILD_DIR / f"{tag}_hi.bin").read_bytes()
    return low, high


def B(tag, address, size=1):
    low, high = images(tag)
    if 0 <= address < 0x100000:
        data = low[address:address + size]
    elif 0x200000 <= address < 0x300000:
        offset = address - 0x200000
        data = high[offset:offset + size]
    else:
        data = b""
    if len(data) != size:
        raise ValueError(f"{tag} : lecture hors fenêtre ({address:#x}, {size} octets)")
    return data


def W(tag, address):
    return struct.unpack(">H", B(tag, address, 2))[0]


def L(tag, address):
    return struct.unpack(">I", B(tag, address, 4))[0]

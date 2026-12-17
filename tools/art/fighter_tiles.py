"""Compile user-authored indexed frames into a deduplicated tile atlas.

No ROM reads/writes. Atlas indices are logical ordinals, not allocated sprite
addresses. A later ownership audit must assign each ordinal a legal tile.
"""
from dataclasses import dataclass
from typing import Mapping, Optional

from tiles import encode_tile, decode_tile

TILE_SIZE = 128
SIDE = 16


@dataclass(frozen=True)
class Frame:
    columns: int
    rows: int
    # Column-major format; None means an explicit transparent cell.
    cells: tuple[Optional[int], ...]


@dataclass(frozen=True)
class Atlas:
    tiles: tuple[bytes, ...]
    frames: tuple[tuple[str, Frame], ...]

    def references(self, physical_indices):
        """Map logical tile ordinals to explicit physical indices, no writes."""
        indices = tuple(physical_indices)
        if (len(indices) != len(self.tiles)
                or any(type(i) is not int or not 0 <= i < 0x40000 for i in indices)
                or len(set(indices)) != len(indices)):
            raise ValueError('Provide a distinct lower-C32 index for every tile')
        return {name: tuple(None if cell is None else indices[cell]
                            for cell in frame.cells)
                for name, frame in self.frames}


def compile_frames(frames: Mapping) -> Atlas:
    """Input is a mapping of names to rectangular arrays of indices 0..15.

    All frames must use one caller-supplied palette; index zero is transparent.
    Dimensions are multiples of 16, up to 32 x 32 hardware tiles. Identical
    tiles across frames share a logical ordinal. No mirroring, re-quantization
    or palette reassignment is attempted.
    """
    if not isinstance(frames, Mapping) or not frames:
        raise ValueError('At least one indexed frame required')
    if any(not isinstance(name, str) or not name for name in frames):
        raise ValueError('Invalid frame name')
    tiles, ids, result = [], {}, []
    for name in sorted(frames):
        pixels = tuple(tuple(row) for row in frames[name])
        h, w = len(pixels), len(pixels[0]) if pixels else 0
        if not (SIDE <= w <= 32 * SIDE and SIDE <= h <= 32 * SIDE
                and w % SIDE == h % SIDE == 0
                and all(len(row) == w for row in pixels)
                and all(type(pixel) is int and 0 <= pixel < 16
                        for row in pixels for pixel in row)):
            raise ValueError(f'Invalid 4bpp tile-aligned frame: {name}')
        cells = []
        for x in range(0, w, SIDE):
            for y in range(0, h, SIDE):
                block = [list(row[x:x + SIDE]) for row in pixels[y:y + SIDE]]
                if not any(pixel for row in block for pixel in row):
                    cells.append(None)
                    continue
                raw = bytearray(TILE_SIZE)
                encode_tile(raw, 0, block)
                raw = bytes(raw)
                if decode_tile(raw, 0) != block:
                    raise ValueError('Tile encode/decode mismatch')
                if raw not in ids:
                    ids[raw] = len(tiles)
                    tiles.append(raw)
                cells.append(ids[raw])
        result.append((name, Frame(w // SIDE, h // SIDE, tuple(cells))))
    if not tiles:
        raise ValueError('Atlas has no visible tiles')
    return Atlas(tuple(tiles), tuple(result))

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


@dataclass(frozen=True)
class FlipCell:
    ordinal: int
    # Neo Geo SCB1 bits: horizontal=1, vertical=2. No auto-animation.
    flags: int

    def __post_init__(self):
        if type(self.ordinal) is not int or self.ordinal < 0 or type(self.flags) is not int or not 0 <= self.flags <= 3:
            raise ValueError('Invalid tile ordinal or flip flags')


@dataclass(frozen=True)
class FlipFrame:
    columns: int
    rows: int
    cells: tuple[Optional[FlipCell], ...]


@dataclass(frozen=True)
class FlipAtlas:
    """Canonical graphics plus explicit per-cell orientation, not a ROM layout."""
    tiles: tuple[bytes, ...]
    frames: tuple[tuple[str, FlipFrame], ...]

    def references(self, physical_indices):
        indices = tuple(physical_indices)
        if (len(indices) != len(self.tiles)
                or any(type(i) is not int or not 0 <= i < 0x40000 for i in indices)
                or len(set(indices)) != len(indices)):
            raise ValueError('Provide a distinct lower-C32 index for every tile')
        return {name: tuple(None if cell is None else (indices[cell.ordinal], cell.flags)
                            for cell in frame.cells)
                for name, frame in self.frames}

    def scb1_words(self, physical_indices, palette):
        """Return (tile low word, attribute word) per visible cell.

        Transparent cells stay None. Auto-animation is intentionally not an
        option; remapped tiles need a separate contiguous-run policy for it.
        Physical ownership and C32 reserved mappings are external checks.
        """
        if type(palette) is not int or not 0 <= palette <= 255:
            raise ValueError('Palette outside 8-bit attribute range')
        return {name: tuple(None if cell is None else
                            (cell[0] & 0xffff, (palette<<8)|((cell[0]>>16)<<4)|cell[1])
                            for cell in cells)
                for name,cells in self.references(physical_indices).items()}


def orient_tile(pixels, flags):
    """Involutive flips only; no rotations, palette changes or approximations."""
    if type(flags) is not int or not 0 <= flags <= 3:
        raise ValueError('Invalid flip flags')
    rows = pixels[::-1] if flags & 2 else pixels
    return [list(row[::-1] if flags & 1 else row) for row in rows]


def compile_frames_with_flips(frames: Mapping) -> FlipAtlas:
    """Deduplicate original indexed tiles modulo hardware H/V flips.

    The existing exact atlas remains unchanged. Every stored cell can be
    reconstructed bit-for-bit by applying its explicit flags. The canonical
    representation is byte-lexical minimum and ties use the smallest flag.
    """
    exact = compile_frames(frames)
    unique, ids, mapping = [], {}, []
    for src in exact.tiles:
        pixels = decode_tile(src, 0)
        candidates = []
        for flags in range(4):
            buf = bytearray(TILE_SIZE)
            encode_tile(buf, 0, orient_tile(pixels, flags))
            candidates.append((bytes(buf),flags))
        target, flags = min(candidates)
        if orient_tile(decode_tile(target,0),flags) != pixels:
            raise ValueError('Flip canonicalization did not round-trip')
        if target not in ids:
            ids[target] = len(unique)
            unique.append(target)
        mapping.append(FlipCell(ids[target],flags))
    result = tuple((name,FlipFrame(frame.columns,frame.rows,
                                   tuple(None if cell is None else mapping[cell]
                                         for cell in frame.cells)))
                   for name,frame in exact.frames)
    return FlipAtlas(tuple(unique),result)

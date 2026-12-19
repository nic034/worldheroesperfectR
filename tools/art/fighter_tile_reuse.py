"""Plan original/authorized sprite placement without writing to ROM.

A reuse grant is permission to reference unchanged bytes, not permission to
overwrite them. Both layouts must contain exactly the same encoded tile.
A write grant additionally requires complete zero tiles in both layouts.
Hashes bind the input and evidence; they do not prove ownership by themselves.
"""
from dataclasses import dataclass
import hashlib
import re

from fighter_tiles import FlipAtlas, FlipFrame, FlipCell, TILE_SIZE, orient_tile
from tiles import decode_tile, encode_tile

LIMIT=0x40000


def digest(data):
    return hashlib.sha256(data).hexdigest()


def need(ok,message):
    if not ok:
        raise ValueError(message)


@dataclass(frozen=True)
class TileGrant:
    first: int
    end: int
    kind: str
    standard_sha256: str
    c32_sha256: str
    evidence_sha256: str

    def __post_init__(self):
        need(type(self.first) is int and type(self.end) is int and
             0<=self.first<self.end<=LIMIT,'invalid grant interval')
        need(self.kind in ('reuse','write'),'invalid grant purpose')
        need(all(isinstance(x,str) and re.fullmatch(r'[0-9a-f]{64}',x)
                 for x in (self.standard_sha256,self.c32_sha256,self.evidence_sha256)),
             'invalid grant fingerprints')


@dataclass(frozen=True)
class TilePlan:
    atlas: FlipAtlas
    indices: tuple[int,...]
    writes: tuple[tuple[int,bytes],...]
    reused: tuple[int,...]

    def scb1_words(self,palette):
        return self.atlas.scb1_words(self.indices,palette)


def variants(tile):
    need(type(tile) is bytes and len(tile)==TILE_SIZE and any(tile),'invalid visible atlas tile')
    pixels=decode_tile(tile,0)
    out={}
    for flags in range(4):
        raw=bytearray(TILE_SIZE)
        encode_tile(raw,0,orient_tile(pixels,flags))
        out.setdefault(bytes(raw),flags)
    return out


def plan_tiles(atlas,standard,c32,grants,*,excluded=()):
    """Maximize reuse within explicit grants, then allocate remaining tiles.

    Matching is exact, including palette indices. Per-cell hardware flip bits
    are composed offline; this does not increase runtime sprite operations.
    Protected ranges must be supplied by the platform-specific caller.
    """
    need(isinstance(atlas,FlipAtlas) and bool(atlas.tiles),'expected visible flip atlas')
    need(type(standard) is bytes and type(c32) is bytes and len(standard)==len(c32)
         and 0<len(standard)<=LIMIT*TILE_SIZE and len(standard)%TILE_SIZE==0,
         'invalid paired sprite regions')
    count=len(standard)//TILE_SIZE
    excluded=tuple(excluded)
    need(all(type(a) is int and type(b) is int and 0<=a<b<=LIMIT for a,b in excluded),
         'invalid excluded interval')
    grants=tuple(grants)
    need(all(isinstance(g,TileGrant) for g in grants),'expected explicit grants')
    grants=sorted(grants,key=lambda g:g.first)
    need(all(a.end<=b.first for a,b in zip(grants,grants[1:])),'overlapping grants')
    hashes=(digest(standard),digest(c32))
    for g in grants:
        need((g.standard_sha256,g.c32_sha256)==hashes,'source fingerprint mismatch')
        need(g.end<=count,'grant outside provided region')
        need(all(g.end<=a or g.first>=b for a,b in excluded),'grant overlaps protected interval')
        if g.kind=='write':
            a,b=g.first*TILE_SIZE,g.end*TILE_SIZE
            need(not any(standard[a:b]) and not any(c32[a:b]),'write grant is not blank in both layouts')
    # Distinct flip orbits cannot compete for the same physical tile. This
    # makes picking the first match per orbit globally optimal for write count.
    lookup={}
    for ordinal,tile in enumerate(atlas.tiles):
        for raw,flags in variants(tile).items():
            need(raw not in lookup,'atlas has duplicate flip orbits')
            lookup[raw]=(ordinal,flags)
    chosen={}
    free=[]
    for g in grants:
        if g.kind=='write':
            free.extend(range(g.first,g.end))
            continue
        for index in range(g.first,g.end):
            a=index*TILE_SIZE
            raw=standard[a:a+TILE_SIZE]
            match=lookup.get(raw)
            if match is not None and raw==c32[a:a+TILE_SIZE]:
                ordinal,flags=match
                chosen.setdefault(ordinal,(index,flags,raw))
    reused=tuple(chosen[i][0] for i in sorted(chosen))
    missing=[i for i in range(len(atlas.tiles)) if i not in chosen]
    need(len(free)>=len(missing),'insufficient explicit writable tile capacity')
    writes=[]
    for ordinal,index in zip(missing,free):
        raw=atlas.tiles[ordinal]
        chosen[ordinal]=(index,0,raw)
        writes.append((index,raw))
    entries=tuple(chosen[i] for i in range(len(atlas.tiles)))
    frames=[]
    seen=set()
    for name,frame in atlas.frames:
        need(isinstance(name,str) and name and name not in seen and isinstance(frame,FlipFrame),
             'invalid atlas frame')
        seen.add(name)
        need(type(frame.columns) is int and type(frame.rows) is int
             and 1<=frame.columns<=32 and 1<=frame.rows<=32
             and len(frame.cells)==frame.columns*frame.rows,'invalid frame geometry')
        cells=[]
        for c in frame.cells:
            if c is None:
                cells.append(None);continue
            need(isinstance(c,FlipCell) and 0<=c.ordinal<len(entries),'invalid cell ordinal')
            cells.append(FlipCell(c.ordinal,c.flags^entries[c.ordinal][1]))
        frames.append((name,FlipFrame(frame.columns,frame.rows,tuple(cells))))
    used={c.ordinal for _,f in frames for c in f.cells if c is not None}
    need(used==set(range(len(entries))),'unreferenced tile in atlas')
    oriented=FlipAtlas(tuple(x[2] for x in entries),tuple(frames))
    indices=tuple(x[0] for x in entries)
    oriented.references(indices)
    return TilePlan(oriented,indices,tuple(writes),reused)

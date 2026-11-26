#!/usr/bin/env python3
"""Tuiles WH2 utilisées par le portage DM (élagage des C-ROM wh2-c1..c6).

  wh2tiles.py --liste RELEVÉS...  : écrit tools/build/dm/wh2_tuiles.txt (plages de 256 tuiles) à partir des tuiles des
                                    images WH2 exportées (statique) et des relevés MAME (fichiers TILES de drive.lua)
  wh2tiles.py --check RELEVÉS...  : signale les tuiles affichées hors des plages gardées (code de sortie 1)

Relevés : fichiers écrits par tools/mame/drive.lua avec TILES=préfixe (un numéro hexadécimal WH2 par ligne).
Variables : WHPR_WORK_DIR (entrées de construction, pour la lecture de la ROM de WH2).
"""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'tools/analyse'), str(ROOT / 'tools/build/dm')]
LISTE = ROOT / 'tools/build/dm/wh2_tuiles.txt'
GRAIN = 256


def image_tiles(rd, trapport, i):
    """Tuiles (numéros WH2) de l'image WH2 i (table 0x295000), types 0, 2 et 3 (WHP 0xA4EC / 0xA542)."""
    p = rd.L('wh2', 0x295000 + i)
    if not 0x200000 <= p < 0x300000:
        return set()
    d = rd.B('wh2', p, 16)
    w, h, t = d[4], d[5], d[6]
    if t == 0:
        return {v[0] & 0x1ffff for v in trapport.decode0(p)[2].values() if v}
    if t not in (2, 3) or (d[8] == 0 and d[9] == 0):
        return set()
    battr = (d[8] << 8) | d[9]
    bt = struct.unpack('>H', d[10:12])[0]
    mp = struct.unpack('>I', d[12:16])[0]
    bank = lambda a: ((a >> 4) & 0xf) << 16
    if t == 3:                                     # masque de bits par colonne, tuiles consécutives
        nb = 1 if h < 8 else (2 if h < 16 else 4)
        m = rd.B('wh2', mp, (w + 1) * nb)
        n = sum(bin(int.from_bytes(m[k * nb:(k + 1) * nb], 'big')).count('1') for k in range(w + 1))
        return {bank(battr) | ((bt + k) & 0xffff) for k in range(n)}
    out, o, cur = set(), 0, battr                  # type 2 : décalages 16 bits, 0x80 changement d'attributs, 0xC0 vides
    m = rd.B('wh2', mp, 8192)
    for _ in range(w + 1):
        r = h + 1
        while r > 0:
            b = m[o]
            if b < 0x80:
                out.add(bank(cur) | ((bt + struct.unpack('>H', m[o:o + 2])[0]) & 0xffff)); o += 2; r -= 1
            elif b & 0x40:
                r -= m[o + 1] + 1; o += 2
            else:
                cur = (battr & 0xff00) | ((battr ^ (b & 0x7f)) & 0xff)
                out.add(bank(cur) | ((bt + struct.unpack('>H', m[o + 2:o + 4])[0]) & 0xffff)); o += 4; r -= 1
    return out


def static_tiles():
    import rd
    import trapport
    objids = (list(range(0x4ab0, 0x4b20, 4)) + list(range(0x5e48, 0x5edc, 4)) + list(range(0x57f4, 0x5800, 4))
              + list(range(0x59c4, 0x59d4, 4)))                                      # build_dm.py OBJIDS
    ids = set(objids) | {0x5800, 0x5804, 0x5808, 0x580c, 0x5810, 0x5814, 0x5818, 0x581c}
    ids |= {rd.W('wh2', rd.L('wh2', 0x80000 + 4 * (c * 0x100 + 0x6b))) for c in range(14)}   # squelettes
    for s in (0x12, 0x13, 0x15, 0x16, 0x17, 0x19, 0x1a, 0x1c):
        th = rd.L('wh2', 0x2a094 + 4 * s)
        if th != 0x2a194:
            ids |= set(trapport.stage(th)[2])
    # images citées par le code porté de résultat, d'intro, de bonus et de l'arbitre (mots ressemblant à un numéro
    # d'image valide : sur-ensemble volontaire)
    for lo, hi in ((0xc926, 0xc9d8), (0x1ab7c, 0x1b4d8), (0x1a19a, 0x1a400), (0x19f24, 0x19f60), (0xcac0, 0xcd84)):
        b = rd.B('wh2', lo, hi - lo)
        for o in range(0, len(b) - 1, 2):
            v = struct.unpack('>H', b[o:o + 2])[0]
            if v % 4 == 0 and 0x4000 <= v < 0x6000:
                p = rd.L('wh2', 0x295000 + v)
                if 0x200000 <= p < 0x300000 and rd.B('wh2', p, 8)[6] in (0, 2, 3):
                    ids.add(v)
    tiles = set()
    for i in ids:
        tiles |= image_tiles(rd, trapport, i)
    return tiles


def relevés(paths):
    t = set()
    for p in paths:
        t |= {int(x, 16) for x in open(p) if x.strip()}
    return t


def plages():
    r = []
    for line in open(LISTE):
        if line.strip() and not line.startswith('#'):
            a, b = line.split('-')
            r.append((int(a, 16), int(b, 16)))
    return r


def main():
    mode, paths = sys.argv[1], sys.argv[2:]
    if mode == '--liste':
        keep = static_tiles() | relevés(paths)
        blocks = sorted({t // GRAIN for t in keep})
        r = []
        for b in blocks:
            if r and b == r[-1][1] + 1:
                r[-1][1] = b
            else:
                r.append([b, b])
        head = [l for l in open(LISTE) if l.startswith('#')] if LISTE.exists() else []
        LISTE.write_text(''.join(head) + ''.join(f'{a * GRAIN:05x}-{b * GRAIN + GRAIN - 1:05x}\n' for a, b in r))
        print(f'{len(blocks) * GRAIN} tuiles gardées en {len(r)} plages')
        return 0
    r = plages()
    hors = sorted(t for t in relevés(paths) if not any(a <= t <= b for a, b in r))
    print(f'{len(hors)} tuile(s) affichée(s) hors des plages gardées' + (' : ' + ' '.join(f'{t:05x}' for t in hors[:40]) if hors else ''))
    return 1 if hors else 0


if __name__ == '__main__':
    sys.exit(main())

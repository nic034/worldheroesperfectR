#!/usr/bin/env python3
"""Compare, à position de couches égale, les empreintes des sprites de décor relevées par tools/mame/bgsig.lua.

Usage : bgsig.py WH2.txt WHPR.txt
Pour chaque position (X/Y des trois couches) vue dans les deux jeux et chaque emplacement 1-81, l'écart est compté si
aucune empreinte de WHP R n'a été vue dans WH2 à cette position (les éléments animés donnent plusieurs empreintes : on
compare des ensembles). Sortie : nombre de positions communes, emplacements en écart, exemples (image WH2, image WHP R).
"""
import sys
from collections import defaultdict


def load(path):
    d = defaultdict(lambda: defaultdict(set))
    first = {}
    for line in open(path):
        head, hs = line.rstrip("\n").split("|")[:2]
        fr, sig = head.split(" ", 1)
        for sl, hv in enumerate(hs.split(","), 1):
            d[sig][sl].add(hv)
        first.setdefault(sig, int(fr))
    return d, first


def main():
    a, fa = load(sys.argv[1])
    b, fb = load(sys.argv[2])
    common = sorted(set(a) & set(b))
    bad = defaultdict(list)
    for sig in common:
        for sl in range(1, 82):
            if not (a[sig][sl] & b[sig][sl]):
                bad[sl].append(sig)
    print(f"positions : WH2 {len(a)}, WHP R {len(b)}, communes {len(common)}")
    nb = sum(len(v) for v in bad.values())
    print(f"écarts (position, emplacement) : {nb}")
    for sl in sorted(bad)[:12]:
        sig = bad[sl][0]
        print(f"  emplacement {sl:2d} : {len(bad[sl])} positions, ex. « {sig} » (WH2 image {fa[sig]}, WHP R image {fb[sig]})")
    if len(bad) > 12:
        print(f"  … {len(bad) - 12} autres emplacements : {sorted(bad)[12:]}")
    return 1 if nb else 0


if __name__ == "__main__":
    sys.exit(main())


def columns(path, groups=((1, 21), (50, 81))):
    """Colonnes (tuiles seules) et paires de colonnes voisines à l'écran, par groupe d'emplacements (couche)."""
    seen, pairs, frames = set(), set(), {}
    for line in open(path):
        parts = line.rstrip("\n").split("|")
        fr = int(parts[0].split(" ", 1)[0])
        cols = [c.split(":") for c in parts[2].split(",")]
        for lo, hi in groups:
            byx = {}
            for sl in range(lo, hi + 1):
                x, t = cols[sl - 1]
                if t == "0":
                    continue
                seen.add((lo, t)); frames.setdefault((lo, t), fr)
                byx[int(x)] = t
            for x, t in byx.items():
                n = byx.get((x + 16) % 512)
                if n is not None:
                    pairs.add((lo, t, n)); frames.setdefault((lo, t, n), fr)
    return seen, pairs, frames

#!/usr/bin/env python3
"""Compare le déroulé du tirage au sort du MODE SELECT entre WH2 et WHP R (CSV produits par tools/mame/toss.lua).

Les empreintes brutes ne sont pas comparables d'un jeu à l'autre : la trame de fond, les palettes et la numérotation
des tuiles FIX diffèrent volontairement. On compare donc la *forme* de l'animation : pour chaque composante
(FIX, sprites, palettes, $4131, $4555), la liste des images où elle change et la suite d'états abstraits
(A, B, A, B, ... dans l'ordre d'apparition). Le tirage est une alternance : même nombre d'alternances, même cadence
et même état final attendus.

    python3 tools/analyse/tosscmp.py wh2.csv whp.csv [--from 120] [--tol 2]
"""
import argparse
import csv
import sys

COLS = ("fix", "spr", "pal", "m4131", "m4555")


def load(path):
    with open(path, newline="") as f:
        return [r for r in csv.DictReader(f)]


def changes(rows, col, start):
    """Images (relatives à l'entrée) où la composante change, et suite d'états abstraits."""
    ids, seq, frames, prev = {}, [], [], None
    for r in rows:
        rel = int(r["rel"])
        if rel < start:
            prev = r[col]
            continue
        v = r[col]
        if v != prev:
            ids.setdefault(v, chr(ord("A") + len(ids)) if len(ids) < 26 else "?")
            frames.append(rel)
            seq.append(ids[v])
            prev = v
    return frames, "".join(seq)


def periods(frames):
    return [b - a for a, b in zip(frames, frames[1:])]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("wh2")
    ap.add_argument("whp")
    ap.add_argument("--from", dest="start", type=int, default=100,
                    help="première image observée (après la validation du J1, par défaut 100)")
    ap.add_argument("--tol", type=int, default=2, help="écart toléré en images sur chaque changement")
    a = ap.parse_args()
    ref, test = load(a.wh2), load(a.whp)
    bad = 0
    for col in COLS:
        fr, sr = changes(ref, col, a.start)
        ft, st = changes(test, col, a.start)
        print(f"== {col}")
        print(f"   WH2   : {len(fr):3d} changements, états {sr[:60]}{'…' if len(sr) > 60 else ''}")
        print(f"   WHP R : {len(ft):3d} changements, états {st[:60]}{'…' if len(st) > 60 else ''}")
        if fr:
            print(f"   cadence WH2   : {periods(fr)[:20]}")
        if ft:
            print(f"   cadence WHP R : {periods(ft)[:20]}")
        if col in ("spr",) and len(fr) > 0.8 * len(ref):
            print("   (change presque à chaque image dans WH2 : trame animée, non comparée)")
            continue
        same_shape = sr == st
        same_time = len(fr) == len(ft) and all(abs(x - y) <= a.tol for x, y in zip(fr, ft))
        if col in ("m4131", "m4555", "fix"):
            ok = same_shape and same_time
            if not ok:
                bad += 1
                print("   ÉCART : forme ou cadence différente de WH2")
                for x, y in zip(fr, ft):
                    if abs(x - y) > a.tol:
                        print(f"     premier écart : WH2 image {x}, WHP R image {y}")
                        break
            else:
                print("   identique à WH2 (forme et instants)")
        else:
            print("   " + ("identique à WH2" if same_shape and same_time else "différent (informatif)"))
    fin_ref, fin_test = ref[-1]["m4131"], test[-1]["m4131"]
    print(f"Mode final : WH2 {fin_ref}, WHP R {fin_test}")
    if fin_ref != fin_test:
        # Pas une erreur en soi : WHP R entre dans le sélecteur avec l'état WH2 capturé (compteurs compris),
        # WH2 avec ses propres compteurs. Lancer plusieurs décalages D et vérifier que les deux issues existent.
        print("note : issue différente avec les mêmes entrées (graine différente) ; comparer sur plusieurs D")
    print("RÉSULTAT :", "identique à WH2" if bad == 0 else f"{bad} écart(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

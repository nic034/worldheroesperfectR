"""Comparaison des sprites de décor (emplacements 1-99) entre WH2 et WHP R, à partir des VRAM relevées par
tools/mame/bgcheck.lua (OUT_<n>.bin + OUT_<n>.txt).

Usage : python3 bgcompare.py PREFIXE_WH2 PREFIXE_WHPR [n ...]
Pour chaque point de contrôle n, les tuiles sont ramenées à la numérotation WH2 (bit 18 de WHP R retiré) et comparées
emplacement par emplacement ; la palette n'est pas comparée (cases renumérotées en DM). Un écart n'est significatif que si
les positions de couches (fichiers .txt) sont égales.
"""
import struct, sys


def load(prefix, n):
    d = open(f'{prefix}_{n}.bin', 'rb').read()
    v = struct.unpack('>%dH' % (len(d) // 2), d)
    pos = open(f'{prefix}_{n}.txt').read().split()
    return v, pos


def sprite(v, s, wh2):
    scb3 = v[0x8200 + s]
    h = scb3 & 0x3f
    sticky = (scb3 >> 6) & 1
    tiles = []
    for i in range(min(h, 32)):
        lo, at = v[s * 64 + 2 * i], v[s * 64 + 2 * i + 1]
        t = lo | (((at >> 4) & 0xf) << 16)
        if not wh2 and t >= 0x40000:
            t -= 0x40000
        tiles.append((t, at & 0xf))          # tuile, retournements et bits bas (palette exclue)
    return h, sticky, tiles


def main():
    a, b = sys.argv[1], sys.argv[2]
    ns = [int(x) for x in sys.argv[3:]] or [1, 2, 3]
    total = 0
    for n in ns:
        va, pa = load(a, n)
        vb, pb = load(b, n)
        same = pa[:3] == pb[:3]               # couches 0, 4, 8 (la caméra propre à chaque jeu est ignorée)
        diff = []
        for s in range(1, 100):
            sa, sb = sprite(va, s, True), sprite(vb, s, False)
            if sa != sb:
                diff.append(s)
        total += len(diff) if same else 0
        print(f'point {n} : couches {"égales" if same else "différentes"} (WH2 {" ".join(pa[:6])} / WHP R {" ".join(pb[:6])}) ;'
              f' {len(diff)} emplacements différents : {diff[:40]}')
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main())

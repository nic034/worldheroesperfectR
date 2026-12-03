"""Carte des PC interrompus pour l'interruption ligne à ligne du sol (b2code.s, RSLOW).

Le registre d'adresse VRAM du LSPC n'est pas relisible. Quand l'interruption du sol tombe au milieu d'une routine de
WHP qui écrit en VRAM, elle ne peut écrire sa ligne que si elle sait remettre l'adresse de la routine ensuite, ou si
l'accès VRAM suivant de la routine pose lui-même l'adresse. Ce fichier donne, pour chaque instruction (PC interrompu =
instruction suivante), la manière de faire.

Genres (un quartet par mot de code) :
  0 : inconnu -> ligne sautée (comportement précédent)
  1 : sûr : l'accès VRAM suivant de la routine pose l'adresse (ou la routine a fini ses écritures)
  2 : adresse = d2 (adresse de départ posée, d0 pas encore chargé)
  3, 4, 5 : colonne SCB1 (VRAMMOD 1, tuile puis attribut) : d2 + 2*(d3 - d0) + 0 / 1 / 2
  6, 7 : effacement SCB3 0xBBF8 (VRAMMOD 1) : 0x8200 + d3/2 + 0 / 1
Vérifié sous MAME par tools/mame/rsck.lua (adresse remise = adresse réelle de la routine à l'écriture suivante).
"""
RANGES = [
    # moteur de sprites 0xBB5E : recherche de l'objet suivant ; chaque routine d'objet (0xBC18, 0xCB1E, 0xCD3A) et
    # l'effacement 0xBBD8 posent l'adresse avant d'écrire
    (0xbba2, 0xbbfc, 1),
    # effacement des Y inutilisés : adresse posée en 0xBBF8, d3 = 2 x n° de sprite, +2 après chaque mot écrit
    (0xbbfc, 0xbc06, 6), (0xbc06, 0xbc0c, 7), (0xbc0c, 0xbc10, 6),
    # boucles de colonnes : chaque appel (0xC39A / 0xC3F0) pose l'adresse
    (0xc06e, 0xc08c, 1), (0xc08e, 0xc0aa, 1),
    # colonne SCB1 0xC39A : adresse d2 posée, d0 = d3 puis dbf ; 2 mots par case
    (0xc39a, 0xc39e, 1), (0xc39e, 0xc3a0, 2),
    (0xc3a0, 0xc3c6, 3), (0xc3c6, 0xc3ca, 4), (0xc3ca, 0xc3d0, 5), (0xc3d0, 0xc3d2, 3),
    (0xc3d4, 0xc3de, 3), (0xc3de, 0xc3e2, 4), (0xc3e2, 0xc3e6, 5), (0xc3e6, 0xc3e8, 3), (0xc3ea, 0xc3f0, 3),
    # colonne SCB1 0xC3F0 à masque de cases (octet 0xC402, mot 0xC42A, long 0xC452)
    (0xc3f0, 0xc3f4, 1), (0xc3f4, 0xc404, 2),
    (0xc404, 0xc40e, 3), (0xc40e, 0xc412, 4), (0xc412, 0xc418, 5), (0xc418, 0xc41c, 3), (0xc41c, 0xc420, 4),
    (0xc420, 0xc426, 5), (0xc426, 0xc428, 3),
    (0xc42a, 0xc42c, 2),
    (0xc42c, 0xc436, 3), (0xc436, 0xc43a, 4), (0xc43a, 0xc440, 5), (0xc440, 0xc444, 3), (0xc444, 0xc448, 4),
    (0xc448, 0xc44e, 5), (0xc44e, 0xc450, 3),
    (0xc452, 0xc454, 2),
    (0xc454, 0xc45e, 3), (0xc45e, 0xc462, 4), (0xc462, 0xc468, 5), (0xc468, 0xc46c, 3), (0xc46c, 0xc470, 4),
    (0xc470, 0xc476, 5), (0xc476, 0xc478, 3),
    # 0xF9E0 : écritures faites interruptions masquées, puis retour
    (0xfa06, 0xfa08, 1), (0xfa14, 0xfa16, 1),
]
GAP = 16   # trou maximal (octets) avant d'ouvrir une nouvelle région


def kind(pc):
    for a, b, k in RANGES:
        if a <= pc < b:
            return k
    return 0


def regions():
    """Régions [début, fin) de longueur multiple de 8 couvrant toutes les plages."""
    rs = []
    for a, b, _ in sorted(RANGES):
        if rs and a - rs[-1][1] <= GAP:
            rs[-1][1] = max(rs[-1][1], b)
        else:
            rs.append([a, b])
    return [(a, a + ((b - a + 7) & ~7)) for a, b in rs]


# ordre des tests : régions les plus souvent interrompues d'abord (relevé MAME, stages 0x15 et 0x18)
ORDER = [0xc39a, 0xbba2, 0xc06e, 0xfa06]


def emit():
    """Table des régions (rsmap.inc) : début, longueur, carte (relative au mot), dans l'ordre de ORDER ; 0 final."""
    rs = sorted(regions(), key=lambda r: ORDER.index(r[0]) if r[0] in ORDER else 99)
    out = ['| généré par tools/build/dm/rsmap.py', 'rsreg:']
    for a, b in rs:
        out.append(f'        .word   {a:#x},{b - a:#x}')
        out.append(f'rsoff{a:x}: .word   rsm{a:x}-.')
    out.append('        .word   0')
    return '\n'.join(out) + '\n'


def emit_data():
    """Cartes (rsmapd.inc) : un quartet par mot de code, genre 0-7."""
    out = ['| généré par tools/build/dm/rsmap.py : carte des PC interrompus (un quartet par mot)']
    for a, b in regions():
        nib = [kind(pc) for pc in range(a, b, 2)]
        assert max(nib) <= 7
        by = [(nib[i] << 4) | nib[i + 1] for i in range(0, len(nib), 2)]
        out.append(f'rsm{a:x}:')
        for i in range(0, len(by), 16):
            out.append('        .byte   ' + ','.join(f'{x:#04x}' for x in by[i:i + 16]))
    return '\n'.join(out) + '\n'


def decode(maps):
    """Relit les cartes assemblées : maps = {début de région: octets}."""
    m = {}
    for (a, b) in regions():
        blob = maps[a]
        for k in range((b - a) // 2):
            x = blob[k // 2]
            m[a + 2 * k] = (x >> 4) if k % 2 == 0 else (x & 15)
    return m


if __name__ == '__main__':
    print(emit()); print(emit_data())

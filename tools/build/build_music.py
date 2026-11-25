"""Musique Deathmatch de WH2 pour WHP R : relevés YM2610 -> flux rejoués par l'extension Z80 (src/z80/rp.asm).

Entrée : les relevés de tools/mame/wh2_music.lua (une piste par fichier, écritures YM2610 du pilote de WH2, musique
seule). Rien de ce module n'est une donnée de ROM : tout est produit au moment de la construction.

Traitement d'une piste :
  1. tics : toutes les écritures entre deux acquittements du timer A (registre 0x27 = 0x1F) forment un tic. Le pilote
     WH2 joue sa musique dans les interruptions des timers A et B ; une écriture faite sous le timer B part au tic A
     suivant (écart < une période du timer A, 4 à 6 ms), l'ordre des écritures est conservé.
  2. boucle : période P (en tics) qui fait coïncider le plus de tics ; début de boucle S = fin de l'intro (zone où les
     tics cessent de coïncider), choisi sur une fenêtre où les deux passages sont identiques. Flux = tics [0, S+P),
     puis retour en S.
  3. filtrage : acquittements et timer B (partagés avec WHP) retirés ; canaux ADPCM-A 3 à 5 (effets de WHP) retirés.
  4. échantillons : les adresses ADPCM-A/B de WH2 sont remplacées, à chaque déclenchement, par celles d'une copie de
     l'échantillon dans l'espace V de WHP (réemploi d'une donnée identique, sinon recopie en V4).

Format du flux (lu par rp.asm, fenêtre Z80 0xC000-0xDFFF, banques de 8 Ko ; MAME ne banque que les 256 premiers Ko
de la M1, le flux tient donc sous 0x40000) :
  R V        R < 0x30 : registre R des ports 4/5 (ADPCM-B, LFO, timer A, clé FM)
             R 0x30-0xBF : registre FM ; R & 3 = 1 ou 2 : ports 4/5 (FM1, FM2) ; R & 3 = 0 : ports 6/7, registre R + 1
             (FM5/FM6 canal 1) ; R & 3 = 3 : ports 6/7, registre R - 1 (canal 2)
  Cn V       0xC0-0xD0 : registre ADPCM-A des ports 6/7 pris dans B1REGS[n]
  E0         fin du tic
  E1 n       fin du tic, puis n tics vides
  E2         suite au début de la banque de 8 Ko suivante
  E3         retour au début de boucle (lu au début d'un tic)
Une écriture qui ne change pas la valeur d'un registre est retirée (dans l'intro et dans la boucle, séparément),
sauf pour les registres à effet immédiat ou que les effets de WHP peuvent modifier sans que le rejeu les rétablisse :
clés, commandes ADPCM, drapeaux, timer A, fréquences FM (verrou partagé A4-AE), adresses d'échantillons.
"""
import struct

ACK_A = 0x1F
BANK8K = 0x2000
B1REGS = [0x00, 0x01, 0x08, 0x09, 0x0A, 0x10, 0x11, 0x12, 0x18, 0x19, 0x1A, 0x20, 0x21, 0x22, 0x28, 0x29, 0x2A]


def always(bank, reg):
    """Registres jamais allégés (voir l'en-tête)."""
    if (bank, reg) in {(0, 0x28), (1, 0x00), (0, 0x10), (0, 0x1C), (0, 0x24), (0, 0x25)}:
        return True
    if 0xA0 <= reg <= 0xAE:
        return True
    return (bank == 1 and 0x10 <= reg <= 0x2F) or (bank == 0 and 0x12 <= reg <= 0x15)


def code(bank, reg):
    if bank == 0:
        assert reg < 0x30 or reg & 3 in (1, 2), f"registre {reg:#x} inattendu"
        return reg
    if reg >= 0x30:
        assert reg & 3 in (1, 2), f"registre {reg:#x} (ports 6/7) inattendu"
        return reg - 1 if reg & 3 == 1 else reg + 1
    return 0xC0 + B1REGS.index(reg)


# ----------------------------------------------------------------------------------------------- lecture du relevé
def load(path):
    """Renvoie (piste, [tic, ...]) ; un tic est une liste de (banque, registre, valeur)."""
    track = None
    ticks, cur, addr = [], [], [0, 0]
    ended = False
    for line in open(path):
        part = line.split()
        if not part:
            continue
        if part[0] == "S":
            track = int(part[2], 16)
        elif part[0] == "X":
            raise SystemExit(f"{path} : {' '.join(part[1:])}")
        elif part[0] == "E":
            ended = True
        elif part[0] == "Y":
            port, data = int(part[2]), int(part[3], 16)
            bank = port >> 1
            if port & 1 == 0:
                addr[bank] = data
                continue
            reg = addr[bank]
            if bank == 0 and reg == 0x27:
                if data & 0x3F == ACK_A:
                    ticks.append(cur)
                    cur = []
                continue
            cur.append((bank, reg, data))
    if track is None or not ended:
        raise SystemExit(f"{path} : relevé incomplet")
    return track, ticks


# ------------------------------------------------------------------------------------------------------- boucle
NOTE_REGS = {(0, 0x28), (1, 0x00), (0, 0x10)}     # clé FM, déclenchement ADPCM-A, commande ADPCM-B


def _notes(ticks):
    import numpy as np
    t, c = [], []
    for i, tick in enumerate(ticks):
        for bank, reg, val in tick:
            if (bank, reg) in NOTE_REGS:
                t.append(i)
                c.append(bank << 16 | reg << 8 | val)
    return np.array(t, dtype=np.int64), np.array(c, dtype=np.int64)


def _matched(t, c, period, hi):
    """Pour chaque note de tic < hi : retrouvée P tics plus loin, à un tic près ?"""
    import numpy as np
    keys = t * (1 << 24) + c
    sel = t < hi
    ok = np.zeros(int(sel.sum()), bool)
    for d in (-1, 0, 1):
        ok |= np.isin(keys[sel] + (period + d) * (1 << 24), keys)
    return ok, t[sel]


def find_loop(ticks, pmin=500):
    """Renvoie (S, P, concordance des notes).

    Les effets cadencés par le timer B (enveloppes, vibratos) tombent d'un passage à l'autre dans des tics voisins :
    la période se choisit d'abord sur l'égalité des tics (candidats), puis sur les notes, à un tic près.
    """
    import numpy as np
    n = len(ticks)
    h = np.array([hash(tuple(t)) for t in ticks], dtype=np.int64)
    full = np.array([len(t) > 0 for t in ticks])
    lo = n // 10
    coarse = []
    for p in range(pmin, (n - lo) // 2):
        a, b, m = h[lo:n - p], h[lo + p:n], full[lo:n - p]
        if m.sum():
            coarse.append((((a == b) & m).sum() / m.sum(), p))
    coarse.sort(reverse=True)
    t, c = _notes(ticks)
    scored = []                     # candidat exact (meilleure égalité des tics), concordance des notes à 2 tics près
    for _, p0 in coarse[:12]:
        best_near = max(float(_matched(t, c, p, n - p - 1)[0].mean()) for p in range(p0 - 2, p0 + 3))
        scored.append((best_near, p0))
    best = max(s for s, _ in scored)
    period = min(p for s, p in scored if s >= best - 0.005)
    score = float(_matched(t, c, period, n - period - 1)[0].mean())
    ok, tt = _matched(t, c, period, n - period - 1)
    bad = tt[~ok]
    # fin de l'intro : première zone de 1024 tics sans note manquée, après laquelle moins de 1 % des notes manquent
    start = 0
    for s in sorted(set([0] + [int(b) + 1 for b in bad])):
        later = bad[bad >= s]
        if (later.size == 0 or later[0] >= s + 1024) and later.size <= 0.01 * max(1, int((tt >= s).sum())):
            start = s
            break
    # couture dans un silence : aucune note dans les 4 tics qui entourent S, ni autour de S + P
    quiet = set(t.tolist())
    while any(i in quiet for k in (start, start + period) for i in range(k - 4, k + 5)):
        start += 1
    if start + period > n:
        raise SystemExit(f"boucle non couverte par le relevé (S={start}, P={period}, {n} tics) : allonger DUR")
    return start, period, score


# ---------------------------------------------------------------------------------------------------- filtrage
def keep(bank, reg):
    if bank == 0:
        if reg < 0x10 or reg in (0x26, 0x27) or 0x2D <= reg <= 0x2F:
            return False             # SSG, timer B, acquittements, prédiviseurs : réglages de WHP
        if 0x1D <= reg <= 0x21 or 0x23 <= reg <= 0x23:
            return False
        return True
    if reg in (0x02, 0x03, 0x04, 0x05, 0x06, 0x07):
        return False
    if 0x08 <= reg <= 0x0F:
        return reg - 0x08 < 3        # volume / panoramique des canaux ADPCM-A 0 à 2
    if 0x10 <= reg <= 0x2F:
        return (reg & 7) < 3         # adresses des canaux ADPCM-A 0 à 2
    return True


class Samples:
    """Place les échantillons de WH2 dans l'espace V de WHP R (V1-V3 de WHP, puis V4 à partir de pos)."""

    def __init__(self, v2, vp, v4, pos, base):
        self.v2, self.vp, self.v4, self.pos, self.base = v2, vp, v4, pos, base
        self.index = {}
        for i in range(0, len(vp), 256):
            self.index.setdefault(vp[i:i + 256], []).append(i)
        self.map, self.reused, self.added = {}, 0, 0

    def place(self, start, end):
        key = (start, end)
        if key in self.map:
            return self.map[key]
        data = self.v2[start * 256:(end + 1) * 256]
        assert data and len(data) == (end - start + 1) * 256, key
        hits = [p for p in self.index.get(data[:256], []) if self.vp[p:p + len(data)] == data]
        if hits:
            a = hits[0]
            self.reused += 1
        else:
            found = self.v4.find(data)
            if found >= 0 and found % 256 == 0 and found + len(data) <= self.pos:
                a = self.base + found
                self.reused += 1
            else:
                pos = self.pos
                # un échantillon ADPCM ne doit pas franchir une limite de 1 Mo
                if (self.base + pos) >> 20 != (self.base + pos + len(data) - 1) >> 20:
                    pos = ((self.base + pos) | 0xFFFFF) + 1 - self.base
                assert pos + len(data) <= len(self.v4), "V4 pleine"
                self.v4[pos:pos + len(data)] = data
                self.pos = pos + len(data)
                a = self.base + pos
                self.added += 1
        self.map[key] = (a >> 8, (a + len(data) - 1) >> 8)
        return self.map[key]


def convert(ticks, samples):
    """Filtre les tics et convertit les adresses d'échantillons (réémises à chaque déclenchement)."""
    a_reg = [0] * 0x30
    b_reg = {}
    out = []
    for tick in ticks:
        new = []
        for bank, reg, val in tick:
            if bank == 1 and 0x10 <= reg <= 0x2F:
                a_reg[reg] = val
                continue
            if bank == 0 and 0x12 <= reg <= 0x15:
                b_reg[reg] = val
                continue
            if not keep(bank, reg):
                continue
            if bank == 1 and reg == 0x00:
                val &= 0x87
                if val & 7 == 0:
                    continue
                if not val & 0x80:
                    for ch in range(3):
                        if val >> ch & 1:
                            s = a_reg[0x10 + ch] | a_reg[0x18 + ch] << 8
                            e = a_reg[0x20 + ch] | a_reg[0x28 + ch] << 8
                            ns, ne = samples.place(s, e)
                            new += [(1, 0x10 + ch, ns & 0xFF), (1, 0x18 + ch, ns >> 8),
                                    (1, 0x20 + ch, ne & 0xFF), (1, 0x28 + ch, ne >> 8)]
            if bank == 0 and reg == 0x1C:
                val &= 0x87
            if bank == 0 and reg == 0x10 and val & 0x80:
                s = b_reg.get(0x12, 0) | b_reg.get(0x13, 0) << 8
                e = b_reg.get(0x14, 0) | b_reg.get(0x15, 0) << 8
                ns, ne = samples.place(s, e)
                new += [(0, 0x12, ns & 0xFF), (0, 0x13, ns >> 8), (0, 0x14, ne & 0xFF), (0, 0x15, ne >> 8)]
            new.append((bank, reg, val))
        out.append(new)
    return out


# ----------------------------------------------------------------------------------------------------- encodage
class Stream:
    """Flux écrit à partir d'un décalage de la M1 ; chaque enregistrement tient dans une banque de 8 Ko."""

    def __init__(self, offset):
        self.offset, self.data = offset, bytearray()

    def here(self):
        a = self.offset + len(self.data)
        return a // BANK8K, 0xC000 + a % BANK8K

    def put(self, rec):
        room = BANK8K - (self.offset + len(self.data)) % BANK8K
        if len(rec) + 1 > room:
            self.data.append(0xE2)
            self.data += b"\xFF" * (room - 1)
        self.data += bytes(rec)


def lighten(ticks, start):
    """Retire les écritures sans effet (valeur déjà en place), séparément dans l'intro et dans la boucle."""
    last, out = {}, []
    for i, tick in enumerate(ticks):
        if i == start:
            last = {}
        new = []
        for bank, reg, val in tick:
            if always(bank, reg) or last.get((bank, reg)) != val:
                new.append((bank, reg, val))
                last[(bank, reg)] = val
        out.append(new)
    return out


def encode(ticks, start, period, stream):
    body = lighten(ticks[:start + period], start)
    loop_point = None
    i = 0
    while i < len(body):
        if i == start:
            stream.put(b"")          # passe à la banque suivante si besoin avant de noter le point de boucle
            loop_point = stream.here()
        for bank, reg, val in body[i]:
            stream.put([code(bank, reg), val])
        j = i + 1
        while j < len(body) and not body[j] and j != start:
            j += 1
        empty = j - i - 1
        if empty == 0:
            stream.put([0xE0])
        while empty > 0:
            n = min(empty, 255)
            stream.put([0xE1, n])
            empty -= n
        i = j
    stream.put([0xE3])
    return loop_point


def build(captures, v2, vp, v4, pos, base, m1_offset, log=print):
    """Renvoie (flux, table des pistes de 8 octets par piste + 0xFF, nouvelle position en V4)."""
    samples = Samples(v2, vp, v4, pos, base)
    stream = Stream(m1_offset)
    table = bytearray()
    for path in captures:
        track, ticks = load(path)
        start, period, score = find_loop(ticks)
        conv = convert(ticks, samples)
        first = stream.here()
        loop = encode(conv, start, period, stream)
        size = stream.offset + len(stream.data) - (first[0] * BANK8K + first[1] - 0xC000)
        log(f"piste {track:02x} : {len(ticks)} tics relevés, intro {start}, boucle {period} tics "
            f"(concordance {score:.3f}), {size} octets")
        table += struct.pack("<BBHBHB", track, first[0], first[1], loop[0], loop[1], 0)
    table.append(0xFF)
    log(f"échantillons : {samples.reused} réemployés, {samples.added} recopiés en V4 ; V4 utilisée jusqu'à "
        f"{samples.pos:#x}")
    return bytes(stream.data), bytes(table), samples.pos


if __name__ == "__main__":
    import sys
    from pathlib import Path
    from zipfile import ZipFile
    work = Path(sys.argv[1])
    v2 = (work / "wh2/057-v1.rom").read_bytes() + (work / "wh2/057-v2.rom").read_bytes()
    with ZipFile(work / "whp.zip") as z:
        vp = b"".join(z.read(n) for n in ("090-v1.v1", "064-v2.v2", "090-v3.v3"))
    v4 = bytearray(b"\x80" * 0x200000)
    data, table, end = build(sys.argv[2:], v2, vp, v4, 0xCA500, 0x600000, 0x24000)
    print(len(data), table.hex())

"""Statistiques d'une piste musicale WH2 relevée par tools/mame/ymlog.lua (écritures YM2610 du Z80).

Le relevé ne contient que des écritures de registres lues sous MAME ; aucune donnée de ROM n'est écrite dans le dépôt.
Pour chaque fichier : nombre d'écritures, intervalle des acquittements du timer A (tempo), répartition par section,
nombre d'écritures utiles après suppression des répétitions, période de boucle estimée par les notes FM.

Usage : ym_tracks.py FICHIER:DEBUT [FICHIER:DEBUT ...]    (DEBUT = temps en secondes de la commande de piste)
"""
import bisect
import collections
import statistics
import sys

EVENTS = {(0, 0x28), (1, 0x00), (0, 0x10)}   # note FM, déclenchement ADPCM-A, commande ADPCM-B : toujours conservés


def load(path):
    """Renvoie [(temps, banque, registre, valeur)] : banque 0 = ports 4/5, banque 1 = ports 6/7."""
    writes, addr = [], [0, 0]
    for line in open(path):
        part = line.split()
        if part[0] != "Y":
            continue
        t, port, data = float(part[1]), int(part[2]), int(part[3], 16)
        bank = port >> 1
        if port & 1 == 0:
            addr[bank] = data
        else:
            writes.append((t, bank, addr[bank], data))
    return writes


def section(bank, reg):
    if bank == 0 and 0x24 <= reg <= 0x27:
        return "timer"
    if bank == 0 and reg < 0x10:
        return "SSG"
    if bank == 0 and 0x10 <= reg < 0x20:
        return "ADPCM-B"
    if bank == 1 and reg < 0x30:
        return "ADPCM-A"
    if reg == 0x28 or reg >= 0x30:
        return "FM"
    return "autre"


def dedupe(writes):
    """Supprime les écritures qui ne changent pas la valeur du registre (hors évènements) et les acquittements 0x27."""
    last, kept = {}, []
    for t, bank, reg, data in writes:
        if bank == 0 and reg == 0x27:
            continue
        if (bank, reg) in EVENTS or last.get((bank, reg)) != data:
            kept.append((t, bank, reg, data))
            last[(bank, reg)] = data
    return kept


def loop_period(writes, lo=20.0, hi=80.0):
    """Décalage (s) qui fait coïncider le plus de notes FM avec celles du début ; renvoie (score, période)."""
    notes = [round(t - writes[0][0], 3) for t, b, r, d in writes if b == 0 and r == 0x28 and d >= 0x10]
    best = (0.0, 0.0)
    for ms in range(int(lo * 1000), int(hi * 1000), 5):
        lag, hit, total = ms / 1000, 0, 0
        for t in notes[len(notes) // 10:len(notes) // 3]:
            total += 1
            i = bisect.bisect_left(notes, t + lag - 0.003)
            if i < len(notes) and abs(notes[i] - (t + lag)) <= 0.003:
                hit += 1
        best = max(best, (hit / max(total, 1), lag))
    return best


def main():
    for arg in sys.argv[1:]:
        path, start = arg.rsplit(":", 1)
        writes = [w for w in load(path) if w[0] >= float(start)]
        acks = [t for t, b, r, d in writes if b == 0 and r == 0x27 and d == 0x1F]
        useful = [w for w in writes if not (w[1] == 0 and w[2] == 0x27)]
        count = collections.Counter(section(b, r) for t, b, r, d in useful)
        print(f"{path} : {len(writes)} écritures, durée {writes[-1][0] - writes[0][0]:.1f} s")
        if len(acks) > 1:
            gaps = [b - a for a, b in zip(acks, acks[1:])]
            print(f"  timer A : {len(acks)} acquittements, intervalle médian {statistics.median(gaps) * 1000:.3f} ms")
        print(f"  hors acquittements {len(useful)} {dict(count)} ; après suppression des répétitions {len(dedupe(writes))}")
        score, lag = loop_period(writes)
        print(f"  boucle estimée {lag:.3f} s (concordance des notes {score:.2f})")


if __name__ == "__main__":
    main()

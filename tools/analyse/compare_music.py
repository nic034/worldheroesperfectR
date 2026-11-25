"""Compare la musique rejouée par WHP R à la piste d'origine de WH2 (événements de note, à quelques ms près).

Entrées : un relevé de WHP R pris par tools/mame/ymlog_whpr.lua avec ZPC=1 (adresse Z80 de chaque écriture ; seules
les écritures du moteur de rejeu, adresses 0x8000-0xBFFF, sont retenues) et le relevé WH2 de la même piste
(tools/mame/wh2_music.lua). Événements comparés : clés FM (registre 28h), déclenchements ADPCM-A (registre 00h des
ports 6/7, canaux 0 à 2 ; les adresses d'échantillons diffèrent par construction) et départs ADPCM-B (10h, bit 7).

Le décalage avec WH2 est recalé sur chaque fenêtre de 15 s (±40 ms) : à chaque retour de boucle le rejeu peut
gagner ou perdre un tic du timer A par rapport au relevé de WH2 (la période de WH2 elle-même varie d'un tic d'un
passage à l'autre quand la piste change de tempo) ; un écart constant n'est pas une erreur de rejeu.

Usage : compare_music.py RELEVE_WHPR RELEVE_WH2 PISTE [TOLERANCE_MS]
"""
import bisect
import sys


def events_whpr(path, track):
    addr, start, out = [0, 0], None, []
    for line in open(path):
        p = line.split()
        if p[0] == "C" and start is None and p[3] == track and int(p[1]) > 2000:
            start = float(p[2])
        if p[0] != "Y" or start is None:
            continue
        t, port, data, pc = float(p[1]), int(p[2]), int(p[3], 16), int(p[4], 16)
        bank = port >> 1
        if port & 1 == 0:
            addr[bank] = data
            continue
        if 0x8000 <= pc < 0xC000:
            ev = event(bank, addr[bank], data)
            if ev:
                out.append((t - start, ev))
    return out


def events_wh2(path):
    addr, start, out = [0, 0], None, []
    for line in open(path):
        p = line.split()
        if p[0] == "S":
            start = float(p[1])
        if p[0] != "Y":
            continue
        port, data = int(p[2]), int(p[3], 16)
        bank = port >> 1
        if port & 1 == 0:
            addr[bank] = data
            continue
        ev = event(bank, addr[bank], data)
        if ev:
            out.append((float(p[1]) - start, ev))
    return out


def event(bank, reg, data):
    if bank == 0 and reg == 0x28 and data & 0xF0:
        return f"FM{data & 7}"
    if bank == 1 and reg == 0 and not data & 0x80 and data & 7:
        return f"A{data & 7:x}"
    if bank == 0 and reg == 0x10 and data & 0x80:
        return "B"
    return None


def main():
    whpr, wh2, track = sys.argv[1:4]
    tol = float(sys.argv[4]) / 1000 if len(sys.argv) > 4 else 0.006
    a, b = events_whpr(whpr, track), events_wh2(wh2)
    by = {}
    for t, ev in b:
        by.setdefault(ev, []).append(t)
    span = a[-1][0] if a else 0
    total = 0
    for lo in range(0, int(span) + 1, 15):
        part = [(t, ev) for t, ev in a if lo <= t < lo + 15]
        best = (0, 0.0)
        for ms in range(-40, 41):
            off = ms / 1000
            best = max(best, (sum(1 for t, ev in part if near(by.get(ev, []), t + off, tol)), off))
        total += best[0]
        print(f"  {lo:3d}-{lo + 15:3d} s : {best[0]}/{len(part)} (décalage {best[1] * 1000:+.0f} ms)")
    print(f"piste {track} : {total}/{len(a)} événements retrouvés dans WH2 à {tol * 1000:.0f} ms près ({span:.1f} s)")

def near(times, t, tol):
    i = bisect.bisect_left(times, t - tol)
    return i < len(times) and abs(times[i] - t) <= tol


if __name__ == "__main__":
    main()

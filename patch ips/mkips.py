"""Patchs IPS de WHP R, à partir du jeu WHP d'origine de l'utilisateur, et liste logicielle MAME correspondante.

  creer     whp.zip whpdm.zip DOSSIER    un .ips par fichier de whpdm.zip qui diffère de l'origine, manifeste, XML
  appliquer whp.zip DOSSIER whpdm.zip    reconstruit whpdm.zip (sources retrouvées par CRC, résultat vérifié)
  xml       whpdm.zip neogeo.xml         liste logicielle MAME (hash/neogeo.xml + CRC32 et SHA-1 des fichiers)

Les patchs contiennent des données de WHP et de WH2 (fichiers nouveaux : banques P2, graphismes, sons) : usage
personnel avec ses propres ROM, à ne pas publier (aucune donnée de ROM dans le dépôt). Fichiers nouveaux : patch à
appliquer sur un fichier vide (0 octet). IPS classique, plus la taille finale après « EOF » (troncature) pour les
fichiers raccourcis (Lunar IPS, Flips et PyIPS la lisent). Bibliothèque standard seulement.
"""
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from zlib import crc32

LIMIT, MAXREC, EOFOFS = 1 << 24, 0xFFFF, 0x454F46
HASH = Path(__file__).resolve().parents[2] / 'hash/neogeo.xml'


def ips_create(src, dst):
    """Enregistrements bruts et RLE (suites de 9 octets identiques ou plus) ; jamais d'adresse 0x454F46."""
    assert len(src) <= LIMIT and len(dst) <= LIMIT
    out = bytearray(b'PATCH')

    def lit(a, b):
        while a < b:
            if a == EOFOFS:
                a -= 1                                  # l'octet d'avant est réécrit tel quel
            e = min(b, a + MAXREC)
            out.extend(a.to_bytes(3, 'big') + (e - a).to_bytes(2, 'big') + dst[a:e])
            a = e

    def run(a, b):
        cur = a
        for m in re.finditer(rb'([\s\S])\1{8,}', dst[a:b]):
            s, e = a + m.start(), a + m.end()
            lit(cur, s)
            while s < e:
                if s == EOFOFS:
                    lit(s, s + 1); s += 1; continue
                n = min(e - s, MAXREC)
                if n < 9:
                    lit(s, s + n)
                else:
                    out.extend(s.to_bytes(3, 'big') + b'\0\0' + n.to_bytes(2, 'big') + dst[s:s + 1])
                s += n
            cur = e
        lit(cur, b)

    common, i = min(len(src), len(dst)), 0
    while i < common:
        if src[i] == dst[i]:
            i += 1; continue
        s = last = i
        while i < common and (src[i] != dst[i] or i - last <= 5):
            if src[i] != dst[i]:
                last = i
            i += 1
        run(s, last + 1)
    if len(dst) > common:
        run(common, len(dst))
    out.extend(b'EOF')
    if len(dst) < len(src):
        out.extend(len(dst).to_bytes(3, 'big'))
    raw = bytes(out)
    assert ips_apply(src, raw) == dst, 'aller-retour en échec'
    return raw


def ips_apply(src, raw):
    if raw[:5] != b'PATCH':
        raise ValueError('signature PATCH absente')
    out, p = bytearray(src), 5
    while True:
        a = raw[p:p + 3]; p += 3
        if a == b'EOF':
            tail = raw[p:]
            if len(tail) == 3:
                n = int.from_bytes(tail, 'big')
                out = out[:n] + bytes(max(0, n - len(out)))
            elif tail:
                raise ValueError('données après EOF')
            return bytes(out)
        o, n = int.from_bytes(a, 'big'), int.from_bytes(raw[p:p + 2], 'big'); p += 2
        if n:
            d = raw[p:p + n]; p += n
        else:
            n = int.from_bytes(raw[p:p + 2], 'big'); d = raw[p + 2:p + 3] * n; p += 3
        if o + n > len(out):
            out.extend(bytes(o + n - len(out)))
        out[o:o + n] = d


def members(path):
    with ZipFile(path) as z:
        return {Path(i.filename).name: z.read(i) for i in z.infolist() if not i.is_dir()}


def ident(b):
    return {'taille': len(b), 'crc32': f'{crc32(b):08x}', 'sha1': hashlib.sha1(b).hexdigest()}


def creer(whp, dm, out):
    out.mkdir(parents=True, exist_ok=False)
    src, dst = members(whp), members(dm)
    byname = {}
    for n, b in src.items():                            # 090-c1.rom ou 090-c1.c1 : même clé c1
        byname[n.split('.')[0].split('-')[-1]] = (n, b)
    manifest = []
    for n, b in dst.items():
        key = n.split('.')[0].split('-')[-1]
        key = {'dm-m1.m1': 'm1', 'dm-p2.p2': 'p1'}.get(n, key)   # pilote son étendu ; banques P2 = copies de WHP
        sname, sb = byname[key] if (n.split('-')[0] in ('090', '064') or n in ('dm-m1.m1', 'dm-p2.p2')) and key in byname else ('', b'')
        e = {'cible': n, **{'cible_' + k: v for k, v in ident(b).items()}}
        if sb == b:
            e |= {'source': sname, 'ips': None}         # même fichier, renommé
        else:
            raw = ips_create(sb, b)
            (out / (n + '.ips')).write_bytes(raw)
            e |= {'source': sname or '(fichier vide)', 'source_crc32': f'{crc32(sb):08x}', 'ips': n + '.ips', 'ips_taille': len(raw)}
        manifest.append(e)
    (out / 'manifeste.json').write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + '\n')
    (out / 'vide.bin').write_bytes(b'')
    xml(dm, out / 'neogeo.xml')
    lines = ['WHP R : patchs IPS à appliquer sur le jeu WHP d\'origine (usage personnel, ne pas publier).', '',
             'Une commande : python3 mkips.py appliquer whp.zip <ce dossier> whpdm.zip', '',
             'Ou à la main (PyIPS, Lunar IPS, Flips), fichier par fichier ; « vide.bin » = fichier de 0 octet :', '']
    for e in manifest:
        how = f"copier {e['source']}" if not e['ips'] else f"{e['source']} + {e['ips']}"
        lines.append(f"  {e['cible']:12s} <- {how:40s} CRC32 attendu {e['cible_crc32']}")
    lines += ['', 'Puis : tous les fichiers ci-dessus dans whpdm.zip ; neogeo.xml dans un dossier à part (ne pas remplacer',
              'celui de MAME) ; mame aes -bios unibios40 -hashpath <dossier du xml> -rompath <dossier de whpdm.zip;BIOS> -cart whpdm']
    (out / 'LISEZMOI.txt').write_text('\n'.join(lines) + '\n')
    return manifest


def appliquer(whp, d, outzip):
    src = members(whp)
    bycrc = {f'{crc32(b):08x}': b for b in src.values()}
    manifest = json.loads((d / 'manifeste.json').read_text())
    with ZipFile(outzip, 'x', ZIP_DEFLATED) as z:
        for e in manifest:
            if e['ips'] is None:
                b = next(v for v in src.values() if f'{crc32(v):08x}' == e['cible_crc32'])
            else:
                sb = b'' if e['source'] == '(fichier vide)' else bycrc[e['source_crc32']]
                b = ips_apply(sb, (d / e['ips']).read_bytes())
            if ident(b) != {k[6:]: v for k, v in e.items() if k.startswith('cible_')}:
                raise ValueError(f"{e['cible']} : résultat différent de l'attendu")
            z.writestr(e['cible'], b)


def xml(dm, path):
    files = {n: ident(b) for n, b in members(dm).items()}
    tree = ET.parse(HASH)
    roms = list(tree.iter('rom')); seen = set()
    for i, r in enumerate(roms):
        n = r.get('name')
        if n:                                           # taille déclarée + suites « continue » = taille du fichier
            size = int(r.get('size'), 0)
            for c in roms[i + 1:]:
                if c.get('loadflag') != 'continue': break
                size += int(c.get('size'), 0)
            assert files[n]['taille'] == size, n
            r.set('crc', files[n]['crc32']); r.set('sha1', files[n]['sha1']); seen.add(n)
    assert seen == set(files), set(files) ^ seen
    text = ET.tostring(tree.getroot(), encoding='unicode')
    Path(path).write_text('<?xml version="1.0"?>\n<!DOCTYPE softwarelist SYSTEM "softwarelist.dtd">\n' + text + '\n')


if __name__ == '__main__':
    cmd, *a = sys.argv[1:]
    if cmd == 'creer':
        for e in creer(Path(a[0]), Path(a[1]), Path(a[2])):
            print(e['cible'], e['ips'], e.get('ips_taille', ''))
    elif cmd == 'appliquer':
        appliquer(Path(a[0]), Path(a[1]), Path(a[2]))
    elif cmd == 'xml':
        xml(Path(a[0]), Path(a[1]))
    else:
        raise SystemExit(__doc__)

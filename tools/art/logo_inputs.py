"""Convertit les captures de tools/mame/logo_capture.lua en entrées des scripts d'art.

Entrées (dossier de capture) : title_idx.png, demo_idx.png, demo_pal.bin.
Sorties : logo_can.json (titre : (palette, index) par pixel écran) et logo_iso.png (logo de la démo isolé, 140x80).

Les cartes d'index sont rendues par MAME avec des palettes codées : composante rouge = index 1-15,
vert à fond = palette 0x4F, bleu à fond = 0xFB (titre) ou 0x4D (démo), reste en 0x0FFF.
Les fichiers de référence du projet ont été produits par un décodeur de tuiles dont les plans de bits
sont permutés (b0->b1, b1->b3, b2->b0, b3->b2) ; la conversion reproduit cette numérotation et la
conversion de couleur (composante 5 bits * 255/31, ou * 247/31 si le bit sombre est mis), pour que
pattern_perfect.py et r_titre.py donnent les mêmes tuiles.
"""
import json
import struct
import sys
from pathlib import Path

from PIL import Image

LEVELS = [14, 30, 44, 65, 79, 95, 109, 138, 152, 169, 182, 203, 217, 233, 247]   # rouge MAME de 0x0100..0x0F00
KEY = (247, 247, 247)


def perm(index):
    return ((index & 1) << 1) | ((index & 2) << 2) | ((index & 4) >> 2) | ((index & 8) >> 1)


def conv(color):
    dark = color >> 15
    r = ((color >> 7) & 0x1E) | ((color >> 14) & 1)
    g = ((color >> 3) & 0x1E) | ((color >> 13) & 1)
    b = ((color << 1) & 0x1E) | ((color >> 12) & 1)
    k = 247 if dark else 255
    return tuple(int(v * k / 31) for v in (r, g, b))


def index_map(path, green_pal, blue_pal):
    image = Image.open(path).convert("RGB")
    out = {}
    for y in range(image.height):
        for x in range(image.width):
            r, g, b = image.getpixel((x, y))
            if (r, g, b) == KEY:
                continue
            if r not in LEVELS or not ((g == 247) ^ (b == 247)):
                raise ValueError(f"{path}: couleur inattendue {r, g, b} en {x},{y}")
            out[(x, y)] = (green_pal if g == 247 else blue_pal, perm(LEVELS.index(r) + 1))
    return out


def main():
    capture, output = Path(sys.argv[1]), Path(sys.argv[2])
    output.mkdir(parents=True, exist_ok=True)
    title = index_map(capture / "title_idx.png", 0x4F, 0xFB)
    if len(title) != 14233:
        print(f"attention : {len(title)} pixels de logo au titre (référence 14233)", file=sys.stderr)
    (output / "logo_can.json").write_text(json.dumps({f"{x},{y}": list(v) for (x, y), v in sorted(title.items())}))
    demo = index_map(capture / "demo_idx.png", 0x4F, 0x4D)
    pal = (capture / "demo_pal.bin").read_bytes()
    iso = Image.new("RGBA", (140, 80), (0, 0, 0, 0))
    for (x, y), (p, i) in demo.items():
        if 200 <= x < 340 and y < 80:
            iso.putpixel((x - 200, y), conv(struct.unpack(">H", pal[p * 32 + i * 2:p * 32 + i * 2 + 2])[0]) + (255,))
    iso.save(output / "logo_iso.png")
    print(f"logo_can.json : {len(title)} pixels ; logo_iso.png : {len(demo)} pixels")


if __name__ == "__main__":
    main()

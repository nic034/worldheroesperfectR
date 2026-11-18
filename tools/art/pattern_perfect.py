# Trame de fond du MODE SELECT : « WORLD HEROES 2 » -> « WORLD HEROES PERFECT »
# Entrées : C-ROM de WH2 (057-c1..c6), palette WH2 relevée à l'entrée du MODE SELECT (wh2_ms_pal.bin),
#           logo WHP isolé depuis la démo (logo_iso.png, produit par capture MAME de la démo WHP).
# Sortie  : copies modifiées des C-ROM WH2 (wh2-c1..c6) ; seules les 16 tuiles 0xA452+col+8*ligne changent.
import json, sys, os
from PIL import Image
sys.path.insert(0, os.path.dirname(__file__))
from tiles import load_c, decode_tile, encode_tile

W   = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/work/wh2/'
LOGO= sys.argv[2] if len(sys.argv) > 2 else '/home/claude/art/logo_iso.png'
OUT = sys.argv[3] if len(sys.argv) > 3 else '/home/claude/port/c/'
BASE = 0xA452                      # motif = bloc 4x4 tuiles (64x64), tuile = BASE + col + 8*ligne

c = load_c([(W+'057-c1.rom', W+'057-c2.rom'), (W+'057-c3.rom', W+'057-c4.rom'), (W+'057-c5.rom', W+'057-c6.rom')])
unit = [[0]*64 for _ in range(64)]
for col in range(4):
    for row in range(4):
        px = decode_tile(c, BASE + col + row*8)
        for y in range(16):
            for x in range(16):
                unit[row*16+y][col*16+x] = px[y][x]

# 1) on efface le « 2 » (lignes 28-45), fond = index 15
for y in range(28, 46):
    for x in range(64):
        unit[y][x] = 15
# 2) on pose le mot « PERFECT » du logo WHP : corps -> 3 (orange clair), contour gris -> 12 (orange foncé)
word = Image.open(LOGO).crop((40, 50, 89, 66))
ox, oy = (64 - word.width)//2, 29
for y in range(word.height):
    for x in range(word.width):
        r, g, b, a = word.getpixel((x, y))
        if a:
            gray = abs(r-g) < 25 and abs(g-b) < 30 and r > 150
            unit[oy+y][ox+x] = 12 if gray else 3

for col in range(4):
    for row in range(4):
        encode_tile(c, BASE + col + row*8, [[unit[row*16+y][col*16+x] for x in range(16)] for y in range(16)])
os.makedirs(OUT, exist_ok=True)
P = 0x400000
for k in range(3):
    blk = c[k*P:(k+1)*P]
    open(f'{OUT}wh2-c{2*k+1}.c{2*k+1}', 'wb').write(bytes(blk[0::2]))
    open(f'{OUT}wh2-c{2*k+2}.c{2*k+2}', 'wb').write(bytes(blk[1::2]))
print('trame écrite dans', OUT)

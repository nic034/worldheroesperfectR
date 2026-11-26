# « R » de l'écran titre (World Heroes Perfect R)
# Forme : le R de « PERFECT » du logo WHP (palette 0x4F), extrait de la VRAM du titre (logo_can.json,
#         produit par capture MAME). Contour = index 2, relief bas = index 4 (bleu, 7 px),
#         intérieur = index 13 = rouge pur affiché (0xE90000 à l'écran), sans la texture du logo.
# Sortie : dm-c9 / dm-c10 (4 Ko chacune) = tuiles 0x18000-0x18005 (C-ROM 0xC00000), 2 colonnes x 3 tuiles.
import json, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from tiles import encode_tile

CAN = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/art/logo_can.json'
OUT = sys.argv[2] if len(sys.argv) > 2 else '/home/claude/port/c/'
can = {tuple(map(int, k.split(','))): tuple(v) for k, v in json.load(open(CAN)).items()}

X0, X1, Y0, Y1 = 131, 150, 92, 129          # boîte du R dans le logo (coordonnées écran)
W, H = X1-X0, Y1-Y0
g = [[can.get((X0+x, Y0+y)) for x in range(W)] for y in range(H)]
# remplissage depuis le bord : tout ce qui n'est ni contour ni lettre = extérieur
outside = [[False]*W for _ in range(H)]
st = [(x, y) for x in range(W) for y in (0, H-1)] + [(x, y) for y in range(H) for x in (0, W-1)]
def bandish(v): return v is None or v[0] != 79 or v[1] in (4, 0xB, 9, 8)
while st:
    x, y = st.pop()
    if not (0 <= x < W and 0 <= y < H) or outside[y][x]: continue
    v = g[y][x]
    if v is not None and v[0] == 79 and v[1] == 2: continue
    if not bandish(v): continue
    outside[y][x] = True
    st += [(x+1, y), (x-1, y), (x, y+1), (x, y-1)]
face = [[(not outside[y][x]) and g[y][x] is not None and g[y][x][0] == 79 for x in range(W)] for y in range(H)]

OW, OH, EXT, ox, oy = 32, 48, 7, 2, 1
out = [[0]*OW for _ in range(OH)]
for y in range(H):
    for x in range(W):
        if face[y][x]:
            for d in range(1, EXT+1):
                if y+oy+d < OH: out[y+oy+d][x+ox] = 4
for y in range(H):
    for x in range(W):
        if face[y][x]:
            out[y+oy][x+ox] = g[y][x][1]
for x in range(OW):                          # contour sur le bord haut
    for y in range(1, OH):
        if out[y][x] and out[y][x] != 4 and not out[y-1][x]:
            out[y-1][x] = 2; break
for y in range(OH):                          # intérieur en rouge plein
    for x in range(OW):
        if out[y][x] not in (0, 2, 4): out[y][x] = 13

buf = bytearray(0x2000)                     # 2 x 4 Ko : les 6 tuiles tiennent dans les 512 premiers octets
for col in range(2):
    for row in range(3):
        encode_tile(buf, col*3+row, [[out[row*16+y][col*16+x] for x in range(16)] for y in range(16)])
os.makedirs(OUT, exist_ok=True)
open(OUT+'dm-c9.c9', 'wb').write(bytes(buf[0::2]))
open(OUT+'dm-c10.c10', 'wb').write(bytes(buf[1::2]))
print('R écrit dans', OUT)

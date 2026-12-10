"""Convert approved title artwork to native Neo Geo tiles and palette.
Usage: full_title.py APPROVED_PNG OUT_C_DIRECTORY [preview_dir]
Only the logo is imported; the stock game retains its live prompts and legal text.
"""
import sys,struct
from pathlib import Path
from PIL import Image,ImageDraw
from tiles import encode_tile,decode_tile,pal_rgb
from logo_inputs import perm
src,out=Path(sys.argv[1]),Path(sys.argv[2]); out.mkdir(parents=True,exist_ok=True)
preview=Path(sys.argv[3]) if len(sys.argv)>3 else None
im=Image.open(src).convert('RGB'); assert im.size==(1448,1086),im.size
# Crop the approved artwork, excluding the generated lower-screen labels.
artwork=im.crop((40,36,1408,780)).resize((256,128),Image.Resampling.LANCZOS)
# 15 visible colors, with one opaque black, five blues, red/orange gradient and highlights.
palette=[(0,0,0),(0,0,0),(0,0,48),(0,0,116),(8,16,232),(0,79,247),(0,157,255),(54,223,255),(94,0,8),(172,0,8),(247,0,8),(255,57,0),(255,148,0),(255,225,81),(255,143,143),(255,255,255)]
def hw(rgb):
    r,g,b=(round(v*31/255) for v in rgb)
    return ((r&1)<<14)|((g&1)<<13)|((b&1)<<12)|((r>>1)<<8)|((g>>1)<<4)|(b>>1)
words=[hw(p) for p in palette]; rgb=[pal_rgb(w) for w in words]
palimg=Image.new('P',(1,1)); palimg.putpalette([v for p in rgb[1:] for v in p]+list(rgb[1])*(256-15))
# The animation changes the palette of the first grid. Keep the complete
# flare there and retain both grids so the following C-ROM assets stay aligned.
q=artwork.quantize(palette=palimg,dither=Image.Dither.NONE)
ix=Image.new('P',q.size); ix.putpalette([v for p in rgb for v in p]+[0]*(768-48))
ix.putdata([min(v+1,15) for v in q.getdata()])
frames=(ix,ix)
# One complete 20x14 tile grid per phase. Column-major order for SCB1.
raw=bytearray(2*20*14*128)
for phase,ix in enumerate(frames):
    for col in range(20):
        for row in range(14):
            tile=phase*280+col*14+row
            pixels=[[perm(ix.getpixel(((col-2)*16+x,row*16+y))) if 2<=col<18 and row<8 else perm(1) for x in range(16)] for y in range(16)]
            encode_tile(raw,tile,pixels)
            assert decode_tile(raw,tile)==pixels
(out/'dm-c9.c9').write_bytes(raw[::2]); (out/'dm-c10.c10').write_bytes(raw[1::2]); (out/'title_palette.bin').write_bytes(struct.pack('>16H',*words))
if preview:
    preview.mkdir(parents=True,exist_ok=True)
    for i,img in enumerate(frames):img.convert('RGB').resize((768,384),Image.Resampling.NEAREST).save(preview/f'logo_{i}.png')
print('256x128, 560 tiles, two phases, 15 visible palette entries, tile roundtrip PASS')

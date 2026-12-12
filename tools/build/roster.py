"""19-character selection candidate. Native portraits and navigation, plus Zeus miniature.
CPU-order P1 low and high (bank zero). New image id DB34 uses an originally empty entry.
Default portrait derived from the stock Zeus selection frame.
"""
import struct,zipfile
from pathlib import Path
from tiles import decode_tile,encode_tile
from logo_inputs import perm

def patch(buf,a,old,new):
    assert len(old)==len(new) and buf[a:a+len(old)]==old, (hex(a),buf[a:a+len(old)].hex())
    buf[a:a+len(old)]=new

def apply_roster(lo,hi):
    hi=bytearray(hi)
    for a,old in zip((0x1e322,0x1e326,0x1e32a),(0x1e332,0x1e392,0x1e3f2)):
        patch(lo,a,struct.pack('>I',old),struct.pack('>I',0x1e452))
    for a,old in ((0x1dd20,'6700f94a'),(0x1dd2c,'6700f93e')):
        patch(lo,a,bytes.fromhex(old),bytes.fromhex('4e714e71'))
    # 17 = Zeus. Keep the route from ID 7 and center the new third-row cell.
    for a,old,new in ((0x1e476+7,5,17),(0x1e462+17,0,7),(0x1e476+17,0,5),(0x1e48a+17,0,2),(0x1e49e+17,0,3)):
        patch(lo,a,bytes([old]),bytes([new]))
    patch(lo,0x1e4b2+17*4,bytes(4),bytes.fromhex('70009200'))
    # Reuse stock no-op portrait object for Zeus. New image descriptor in bank 0 padding.
    # Shift the portrait and cursor left by six position units (12 display pixels).
    patch(lo,0x1dca0+6,bytes.fromhex('9000'),bytes.fromhex('8a00'))
    patch(lo,0x1dca0+10,bytes.fromhex('000c'),bytes.fromhex('db34'))
    patch(hi,0x62800+0xdb34,bytes.fromhex('00272800'),bytes.fromhex('002627b0'))
    patch(hi,0x627b0,bytes(16),bytes.fromhex('040000000101030034108230002e9a9e'))
    return bytes(hi)

# Column-major native Zeus idle selection sprite, observed in MAME (palette 34, no flips).
# Coordinates below are relative to the 112x144 frame; source uses hardware color indices.
HEAD_TILES={(2,0):0x26b1c,(1,1):0x36f2f,(2,1):0x36f33,(3,0):0x36f37,(3,1):0x36f38,(4,1):0x36f3c,(1,2):0x36f30,(2,2):0x36f34,(3,2):0x36f39,(4,2):0x36f3d,(5,2):0x36f3f}

def stock_face(stock_zip):
    from PIL import Image
    c=bytearray(0x2000000)
    with zipfile.ZipFile(stock_zip) as z:
        for i,off in zip(range(1,9,2),(0,0x800000,0x1000000,0x1800000)):
            a=next(x for x in z.namelist() if x.endswith(f'c{i}'));b=next(x for x in z.namelist() if x.endswith(f'c{i+1}'))
            A=z.read(a);B=z.read(b);assert len(A)==len(B)
            c[off:off+2*len(A):2]=A;c[off+1:off+2*len(B):2]=B
    # Keep transparency until compositing the face on a dark native palette background.
    frame=Image.new('L',(112,144))
    for (col,row),tile in HEAD_TILES.items():
        px=decode_tile(c,tile);frame.paste(Image.frombytes('L',(16,16),bytes(v for line in px for v in line)),(col*16,row*16))
    return frame.crop((37,11,69,51)).resize((22,30),Image.Resampling.NEAREST)


def portrait_bytes(stock_zip, face_path=None):
    from PIL import Image
    if face_path:
        with Image.open(face_path) as source:
            if source.format != 'PNG' or source.mode not in ('L', 'P') or source.size != (22, 30) or source.getextrema()[1] > 15:
                raise ValueError('Zeus portrait requires a 22 × 30 indexed PNG with color indices 0–15')
            face = Image.frombytes('L', source.size, source.tobytes())
    else:
        face = stock_face(stock_zip)
    thumb=Image.new('L',(32,32));thumb.paste(perm(1),(8,0,32,32));thumb.paste(perm(9),(9,1,31,31))
    for y in range(30):
        for x in range(22):
            v=face.getpixel((x,y))
            if v:thumb.putpixel((x+9,y+1),v)
    raw=bytearray(4*128)
    for col in range(2):
        for row in range(2):
            px=[[thumb.getpixel((col*16+x,row*16+y)) for x in range(16)]for y in range(16)]
            encode_tile(raw,col*2+row,px);assert decode_tile(raw,col*2+row)==px
    return bytes(raw[::2]),bytes(raw[1::2])

import struct
from PIL import Image
def load_c(paths):
    # paths: list of (odd,even) pairs in order -> MAME load16_byte interleave: c1 even bytes, c2 odd bytes
    data=bytearray()
    for a,b in paths:
        A=open(a,'rb').read(); B=open(b,'rb').read()
        x=bytearray(len(A)*2); x[0::2]=A; x[1::2]=B; data+=x
    return data
def decode_tile(c,t,order=(1,0,3,2)):
    base=t*128; px=[[0]*16 for _ in range(16)]
    for bi,(x0,y0) in enumerate(((8,0),(8,8),(0,0),(0,8))):
        for y in range(8):
            off=base+bi*32+y*4
            bs=[c[off+i] for i in range(4)]
            for x in range(8):
                v=0
                for p,bidx in enumerate(order): v|=((bs[bidx]>>x)&1)<<p
                px[y0+y][x0+x]=v
    return px
def pal_rgb(w):
    r=((w>>7)&0x1e)|((w>>14)&1); g=((w>>3)&0x1e)|((w>>13)&1); b=((w<<1)&0x1e)|((w>>12)&1)
    dark=(w>>15)&1
    f=lambda c:int((c*255/31)*(0.97 if dark else 1))
    return (f(r),f(g),f(b))
def encode_tile(c,t,px,order=(1,0,3,2)):
    base=t*128
    for bi,(x0,y0) in enumerate(((8,0),(8,8),(0,0),(0,8))):
        for y in range(8):
            off=base+bi*32+y*4
            bs=[0,0,0,0]
            for x in range(8):
                v=px[y0+y][x0+x]
                for p,bidx in enumerate(order):
                    if (v>>p)&1: bs[bidx]|=1<<x
            for i in range(4): c[off+i]=bs[i]

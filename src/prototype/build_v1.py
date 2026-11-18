import sys,struct,zlib,hashlib
SRC='/home/claude/work/whp/090-p1.rom'
def swap(d):
    b=bytearray(d); b[0::2],b[1::2]=d[1::2],d[0::2]; return bytes(b)
f=swap(open(SRC,'rb').read())
hi,lo=bytearray(f[:0x100000]),bytearray(f[0x100000:])
def patch(addr,new,expect=None):
    if expect is not None:
        cur=bytes(lo[addr:addr+len(expect)])
        assert cur==expect, (hex(addr),cur.hex(),expect.hex())
    lo[addr:addr+len(new)]=new
H=bytes.fromhex
# 1) neutraliser le basculement du flag debug $30cd (bchg -> nops)
patch(0x48aee,H('4e714e714e71'),H('086e000030cd'))
# 2) blocs debug -> nouveau code (verifie qu'on ecrase bien du code garde par $30cd)
for sec,addr,size in (('c1',0x4d564,60),('c2',0x4d5d2,60),('c3',0x4d6de,58)):
    b=open(f'{sec}.bin','rb').read(); assert len(b)<=size
    assert lo[addr-6:addr-2]==H('4a2e30cd'), hex(addr)
    patch(addr,b)
# 3) crochets dans la routine de butee murale 0x4cfc4
patch(0x4cfd6,H('4eb90004d564')+H('4e71'),H('d16d000241ee8100'))
patch(0x4cfec,H('4eb90004d572')+H('4e71'),H('d16d000241ee8000'))
out=swap(bytes(hi)+bytes(lo))
dst=sys.argv[1] if len(sys.argv)>1 else 'whp_dm_p1.rom'
open(dst,'wb').write(out)
print(dst,'crc %08x'%zlib.crc32(out),'sha1',hashlib.sha1(out).hexdigest())

import struct,zipfile,sys
def swap(d):
    b=bytearray(d); b[0::2],b[1::2]=d[1::2],d[0::2]; return bytes(b)
f=swap(open('/home/claude/work/whp/090-p1.rom','rb').read())
hi,lo=bytearray(f[:0x100000]),bytearray(f[0x100000:])
H=bytes.fromhex
def patch(a,new,old=None):
    if old is not None: assert lo[a:a+len(old)]==old,(hex(a),lo[a:a+len(old)].hex())
    lo[a:a+len(new)]=new
patch(0x48aee,H('4e714e714e71'),H('086e000030cd'))
c4=open('c4.bin','rb').read(); assert len(c4)<=58 and lo[0x4d766:0x4d76a]==H('4a2e30cd')
patch(0x4d76c,c4)
c5=open('c5.bin','rb').read(); c6=open('c6.bin','rb').read()
assert len(c5)<=58 and len(c6)<=60 and lo[0x4d7b2:0x4d7b6]==H('4a2e30cd') and lo[0x4d7fc:0x4d800]==H('4a2e30cd')
patch(0x4d7b8,c5); patch(0x4d802,c6)
patch(0x1ae24,H('4eb90004d7b8'),H('4eb90000e7aa'))
patch(0xffc8,H('4eb90004d76c'),H('4eb90001d678'))
c7=open('c7.bin','rb').read(); assert len(c7)<=60 and lo[0x4d5cc:0x4d5d0]==H('4a2e30cd')
patch(0x4d5d2,c7)
patch(0x1711e,H('4eb90004d5d2'),H('4eb900016b6a'))
p1=swap(bytes(hi)+bytes(lo))
bank1=open('bank1.bin','rb').read()
import os
bank2=open('bank2.bin','rb').read() if os.path.exists('bank2.bin') else bytes(hi)
assert len(bank2)==0x100000
p2=swap(bank1+bank2)
src=zipfile.ZipFile('/home/claude/roms_dm/whp.zip')
z=zipfile.ZipFile('/home/claude/roms_aes/whpdm.zip','w',zipfile.ZIP_DEFLATED)
for n in src.namelist():
    if n!='090-p1.p1': z.writestr(n,src.read(n))
for i in range(1,7): z.writestr(f'wh2-c{i}.c{i}',open(f'/home/claude/port/c/wh2-c{i}.c{i}','rb').read())
z.writestr('dm-c9.c9',open('/home/claude/port/c/dm-c9.c9','rb').read()); z.writestr('dm-c10.c10',open('/home/claude/port/c/dm-c10.c10','rb').read())
z.writestr('dm-m1.m1',open('/home/claude/port/c/dm-m1.m1','rb').read()); z.writestr('dm-v4.v4',open('/home/claude/port/c/dm-v4.v4','rb').read())
z.writestr('090-p1.p1',p1); z.writestr('dm-p2.p2',p2); z.close()
open('p1.bin','wb').write(p1); open('p2.bin','wb').write(p2)
print('ok')

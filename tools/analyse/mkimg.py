import sys
def swap(d):
    b=bytearray(d); b[0::2],b[1::2]=d[1::2],d[0::2]; return bytes(b)
# CPU view: 0x000000-0x0FFFFF = file[0x100000:], 0x200000-0x2FFFFF = file[0:0x100000]
for tag,n in (('whp','/home/claude/work/whp/090-p1.rom'),('wh2','/home/claude/work/wh2/057-p1.rom')):
    d=swap(open(n,'rb').read())
    open(f'/home/claude/work/{tag}_lo.bin','wb').write(d[0x100000:])
    open(f'/home/claude/work/{tag}_hi.bin','wb').write(d[:0x100000])
print('ok')

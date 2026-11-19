# Build experiment: WH2 MODE SELECT running inside WHP via banked P2
import sys,re,struct,zipfile,zlib
sys.path.insert(0,'/home/claude/scripts')
from ms_full import full
W='/home/claude/work/'
def swap(d):
    b=bytearray(d); b[0::2],b[1::2]=d[1::2],d[0::2]; return bytes(b)
wh2lo=open(W+'wh2_lo.bin','rb').read(); wh2hi=open(W+'wh2_hi.bin','rb').read()
MAP=[(0x40000,0x50000,0x200000),(0x8000,0x20000,0x248000)]
def reloc(v):
    for a,b,d in MAP:
        if a<=v<b: return v+d
    return None
bank1=bytearray(wh2hi)
for a,b,d in MAP: bank1[a+d-0x200000:b+d-0x200000]=wh2lo[a:b]
def b1addr(cpu_addr_orig):
    # where an original WH2 code byte lives inside bank1 after copy
    if cpu_addr_orig>=0x200000: return cpu_addr_orig-0x200000
    r=reloc(cpu_addr_orig); assert r is not None, hex(cpu_addr_orig); return r-0x200000
log=[]
def patch_long(off,old,new):
    assert bank1[off:off+4]==struct.pack('>I',old),(hex(off),bank1[off:off+4].hex(),hex(old))
    bank1[off:off+4]=struct.pack('>I',new)
# 1) relocate absolute operands in all closure instructions
ENV=[int(x,16) for x in open('/home/claude/port/env_routines.txt').read().split()]
funcs,_=full(entries=tuple([0x4220a,0x42556,0x4255e,0x425a2,0x425e6]+ENV))
import closure
n=0
allins={}
for f,ins in funcs.items():
    for a,i in ins.items():
        if i is not None: allins[a]=i
for a,i in sorted(allins.items()):
        raw=bytes(i.bytes)
        vals=set(int(x,16) for x in re.findall(r'\$([0-9a-f]+)',i.op_str))
        for k in range(2,len(raw)-3,2):
            v=struct.unpack('>I',raw[k:k+4])[0]
            r=reloc(v)
            if r is not None and v>=0x8000 and v in vals:
                patch_long(b1addr(a)+k,v,r); n+=1; log.append((hex(a),i.mnemonic,i.op_str,hex(v),hex(r)))
# 2) inline spawn descriptors (30 bytes after jsr $200942): routine ptr at +8
for a,i in sorted(allins.items()):
        if i.mnemonic=='jsr' and '$200942' in i.op_str:
            o=b1addr(a)+i.size+8; v=struct.unpack('>I',bank1[o:o+4])[0]; r=reloc(v)
            if r: patch_long(o,v,r); n+=1
            # +12..: other longs in descriptor that look like code ptrs in mapped ranges
            for k in range(0,30,2):
                v=struct.unpack('>I',bank1[b1addr(a)+i.size+k:b1addr(a)+i.size+k+4])[0]
                if k!=8 and reloc(v) and (v>>16)==4: print('desc other ptr?',hex(a),k,hex(v))
# 3) pointer tables (jump table + roulette text tables): consecutive longs 0x0004xxxx
def table(addr):
    global n
    o=b1addr(addr); c=0
    while True:
        v=struct.unpack('>I',bank1[o:o+4])[0]
        if (v>>16)!=4 or not reloc(v): break
        patch_long(o,v,reloc(v)); o+=4; c+=1; n+=1
    return c
for t in (0x42546,0x48236,0x49e1c,0x4befa): print('table',hex(t),table(t))
# 4) timeout/player-change exit: jmp $188c8 -> rts
o=b1addr(0x4231e); assert bank1[o:o+2]==bytes.fromhex('4ef9'); bank1[o:o+6]=bytes.fromhex('4e754e714e71')
print('relocations',n)
# 5) trampolines tuiles (+0x40000 tuiles = C-ROM +0x2000000)
import subprocess
T=open('/home/claude/port/tiles.bin','rb').read()
sym={l.split()[2]:int(l.split()[0],16) for l in subprocess.check_output(['m68k-linux-gnu-nm','/home/claude/port/tiles.elf']).decode().split('\n') if l.strip()}
bank1[0x30000:0x30000+len(T)]=T
def site(a,old,tramp,pad):
    old=bytes.fromhex(old); o=a-0x200000; assert bank1[o:o+len(old)]==old,(hex(a),bank1[o:o+len(old)].hex())
    new=bytes.fromhex('4eb9')+struct.pack('>I',sym[tramp])+bytes.fromhex('4e71')*pad
    assert len(new)==len(old); bank1[o:o+len(new)]=new
for l in open('/home/claude/port/tile_sites.txt'):
    a,n,nm,p=l.split(); n=int(n); site(int(a,16),p,nm,(n-6)//2)
S=open('/home/claude/port/snd68.bin','rb').read(); bank1[0x30100:0x30100+len(S)]=S
o=0xa52; assert bank1[o:o+6]==bytes.fromhex('b02e02b66610'),bank1[o:o+6].hex(); bank1[o:o+6]=bytes.fromhex('4ef900230100')
E=open('/home/claude/port/enter.bin','rb').read(); bank1[0x31000:0x31000+len(E)]=E
open('/home/claude/port/bank1.bin','wb').write(bank1)
open('/home/claude/port/reloc.log','w').write('\n'.join(map(str,log)))

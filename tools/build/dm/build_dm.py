"""Construit la banque DM (bank2.bin) et la liste des patchs P1 (dm_patches.json).
Banque = copie de la zone haute WHP ; zone des décors WHP 0x2F7800-0x2FFFFF remplacée."""
import sys,json,struct
sys.path.insert(0,'/home/claude/scripts'); sys.path.insert(0,'/home/claude/port/dm')
import rd, wh2stage as W
R0,R1=0x2f7800,0x300000
bank=bytearray(open('/home/claude/work/whp_hi.bin','rb').read())
bank[R0-0x200000:]=b'\xff'*(R1-R0)
cur=R0
def alloc(n,al=2):
    global cur
    cur=(cur+al-1)&~(al-1); a=cur; cur+=n; assert cur<=R1,'banque pleine'; return a
def put(a,data): bank[a-0x200000:a-0x200000+len(data)]=data
patches=[]
def p1(a,new,old=None): patches.append([a,new.hex(),old.hex() if old else None])
H=bytes.fromhex
# ---- stage DM 0x1A (Skinhead) -> id WHP 0x15
S,ID=0x1a,0x15
L=W.layer(S); P=W.pano(S); src=W.palsrc(S)
used=sorted((set(rd.B('wh2',a)[0] for a in L['pals'])|set(rd.B('wh2',a)[0] for a in P['pals']))-{0})
assert len(used)<=64
remap={old:0xc0+i for i,old in enumerate(used)}; remap[0]=0
# palettes (index WHP 0x400+i)
DMPAL=alloc(32*64)
assert DMPAL==0x2f7800
put(DMPAL,b'\0'*32*64)
for i,old in enumerate(used):
    put(DMPAL+32*i, rd.B('wh2',0x1000+src[old]*32,32))
# palette 0xFF : ombres des persos dans WHP -> couleur de l'ombre WH2 (palette WH2 0xC3 de ce stage)
SHADOW=0xc3
put(DMPAL+32*63, rd.B('wh2',0x1000+src[SHADOW]*32,32))
# liste de palettes du stage (format WHP : 3 triplets dest,src,nombre)
PL=alloc(18)
put(PL, struct.pack('>9H',0,0,0x60, 0x60,0x60,0x60, 0xc0,0x400,0x40))
# couche en colonnes
n=L['end']-L['start']; base=alloc(n); d=bytearray(rd.B('wh2',L['start'],n)); delta=base-L['start']
for a in range(L['start'],L['streams'][0],2):
    v=rd.L('wh2',a)
    if L['start']<=v<L['end']: d[a-L['start']:a-L['start']+4]=struct.pack('>I',v+delta)
for a in L['pals']: d[a-L['start']]=remap[d[a-L['start']]]
for a in L['attrs']:
    assert not d[a-L['start']]&0x40
    d[a-L['start']]|=0x40          # tuiles WH2 en C-ROM +0x2000000 (bit 18)
put(base,bytes(d))
ST=alloc(24)
put(ST, b''.join(struct.pack('>I',p+delta) for p in L['ptr'])+struct.pack('>HH',L['spr'],rd.W('wh2',L['struct']+22)))
# panorama : tables B (0x780) et A (0x640), palettes renumérotées + tuiles WH2 (bit 18)
def pano_copy(src,n):
    d=bytearray(rd.B('wh2',src,n))
    for o in range(0,n,4):
        if d[o]|d[o+1]:
            d[o+2]=remap[d[o+2]]
            assert not d[o+3]&0x40
            d[o+3]|=0x40
    return bytes(d)
PB=alloc(0x780); put(PB,pano_copy(P['B'],0x780))
PA=alloc(0x640); put(PA,pano_copy(P['A'],0x640))
# code panorama WH2 + liaison
import subprocess,re
O0,O1=0x20950c,0x2099e2
pano=bytearray(rd.B('wh2',O0,O1-O0))
for o in range(0,len(pano)-6,2):
    if pano[o:o+4]==bytes.fromhex('4a2e300f') and pano[o+4:o+6]==bytes.fromhex('6600'):
        pano[o+4:o+8]=bytes.fromhex('4e714e71')
open('/home/claude/port/dm/pano.bin','wb').write(pano)
B2C=alloc(0x600)
cmd=f"cd /home/claude/port/dm && m68k-linux-gnu-as -m68000 --defsym PANO_B={PB} --defsym PANO_A={PA} -o b2code.o b2code.s && m68k-linux-gnu-ld -Ttext={B2C:#x} --section-start=.b2={B2C:#x} -o b2code.elf b2code.o && m68k-linux-gnu-objcopy -O binary -j .b2 b2code.elf b2code.bin"
subprocess.check_call(cmd,shell=True)
code=open('/home/claude/port/dm/b2code.bin','rb').read(); assert len(code)<=0x600; put(B2C,code)
syms={}
for l in subprocess.check_output('m68k-linux-gnu-nm /home/claude/port/dm/b2code.elf',shell=True).decode().split('\n'):
    p=l.split()
    if len(p)==3 and p[2].startswith('B2_'): syms[p[2]]=int(p[0],16)
open('/home/claude/port/dm/b2syms.txt','w').write(' '.join(f'--defsym {k}={v}' for k,v in syms.items()))
# patchs P1 : descripteur, liste de palettes, indicateur de couche
desc=struct.pack('>IIII',ST,1,0xa0,0)+b'\0'*16
p1(0x164d6+ID*0x20,desc)
p1(0x17774+ID*4,struct.pack('>I',PL))
p1(0x16916+ID,bytes([1]))
info=dict(syms={k:hex(v) for k,v in syms.items()},stage=hex(S),id=hex(ID),palettes=[hex(x) for x in used],layer=[hex(base),n],struct=hex(ST),plist=hex(PL),free=R1-cur)
open('/home/claude/port/bank2.bin','wb').write(bank)
json.dump(dict(patches=patches,info=info),open('/home/claude/port/dm_patches.json','w'),indent=1)
print(info)

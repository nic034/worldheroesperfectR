# Build experiment: WH2 MODE SELECT running inside WHP via banked P2
import re,struct
from pathlib import Path
from rd import images
from ms_full import full
wh2lo, wh2hi = images('wh2')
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
ENV=[int(x,16) for x in open('env_routines.txt').read().split()]
funcs,_=full(entries=tuple([0x4220a,0x42556,0x4255e,0x425a2,0x425e6]+ENV))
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
T=open('tiles.bin','rb').read(); assert len(T)<=0x100
sym={l.split()[2]:int(l.split()[0],16) for l in subprocess.check_output(['m68k-linux-gnu-nm','tiles.elf']).decode().split('\n') if l.strip()}
bank1[0x30000:0x30000+len(T)]=T
def site(a,old,tramp,pad):
    old=bytes.fromhex(old); o=a-0x200000; assert bank1[o:o+len(old)]==old,(hex(a),bank1[o:o+len(old)].hex())
    new=bytes.fromhex('4eb9')+struct.pack('>I',sym[tramp])+bytes.fromhex('4e71')*pad
    assert len(new)==len(old); bank1[o:o+len(new)]=new
for l in Path(__file__).with_name('tile_sites.txt').read_text().splitlines():
    a,n,nm,p=l.split(); n=int(n); site(int(a,16),p,nm,(n-6)//2)
S=open('snd68.bin','rb').read(); assert len(S)<=0x100
bank1[0x30100:0x30100+len(S)]=S
# Logo routine shares the existing reserved 0x230100-0x230FFF area.
R=open('title_logo.bin','rb').read(); assert len(R)<=0xe00
bank1[0x30200:0x30200+len(R)]=R
o=0xa52; assert bank1[o:o+6]==bytes.fromhex('b02e02b66610'),bank1[o:o+6].hex(); bank1[o:o+6]=bytes.fromhex('4ef900230100')
E=open('enter.bin','rb').read(); assert len(E)<=len(bank1)-0x31000
bank1[0x31000:0x31000+len(E)]=E
# texte du tirage au sort (désaccord à 2 joueurs, WH2 0x4BE6E, imprimé par WH2 0x44A74 en 0xA800 + code) : la police
# de WH2 (tuiles FIX 0x820-0x87F, fond noir) n'existe pas dans la S-ROM de WHP, dont les tuiles 0x8xx sont une autre
# police à fond transparent (le décor rouge passait à travers). Les dessins de WH2 des 20 caractères du texte sont
# recopiés sur des emplacements vides et jamais écrits de la S-ROM de WHP dans 0x800-0x8FF (relevé fixtiles.lua,
# parcours démo, NORMAL et DM : 27 emplacements libres), et les codes du texte traduits (mkp.py applique la copie).
import json
TOSS=0x4be6e; end=bank1.index(0xff,TOSS)
assert bytes(bank1[TOSS:TOSS+12])==b'IN THE EVENT'
SLOTS=list(range(0x814,0x820))+list(range(0x8d8,0x8e0))
chars=sorted(set(bank1[TOSS:end])-{0xfe})
assert len(chars)<=len(SLOTS) and all(c<0xfb for c in chars)
tr={c:s&0xff for c,s in zip(chars,SLOTS)}
for i in range(TOSS,end):
    if bank1[i]!=0xfe: bank1[i]=tr[bank1[i]]
s1p=[(s,0x800+c) for c,s in zip(chars,SLOTS)]
# Cadre de la boîte (six chaînes 0x44BEA-0x44CFE, imprimeur 0x2007A4 : FC 54 = palette 5, tuiles 0x4xx). Les
# tuiles 0x40D-0x42F de la S-ROM de WHP ont un autre dessin (et servent au cadre de WHP, 0x99D2) : glyphes de WH2
# recopiés dans des tuiles de la page 5 vides et jamais écrites (codes ASCII ^ _ ` } ~ DEL de la police, et 0x14,
# 0x1F, 0x8C ; relevé fixtiles.lua att/normal/dm + MODE SELECT à 2 joueurs, 28/11).
BOX=[0x40d,0x40e,0x40f,0x41d,0x41e,0x41f,0x42d,0x42e,0x42f]
BSLOT=[0x55e,0x55f,0x560,0x57d,0x57e,0x57f,0x514,0x51f,0x58c]
btr={t&0xff:n&0xff for t,n in zip(BOX,BSLOT)}
nb=0; i=0x44be4
while True:
    i=bank1.find(b'\xfc\x54',i,0x44d00)
    if i<0: break
    j=bank1.index(0xff,i)
    assert all(c in btr for c in bank1[i+2:j])
    bank1[i+1]=0x55
    for k in range(i+2,j): bank1[k]=btr[bank1[k]]
    nb+=1; i=j
assert nb==6, nb
s1p+=[(n,t) for t,n in zip(BOX,BSLOT)]
json.dump(s1p,open('ms_s1patch.json','w'))

# Keep the cursor code within the original ranges. Play the sound when the
# selected value changes. Confirmation still accepts all four buttons.
cursor_code = Path('mode_cursor.bin').read_bytes()
assert len(cursor_code) == 2 * 50
for index, (addr, old) in enumerate(((0x242b6a, 0x97), (0x242c4c, 0x9d))):
    offset = addr - 0x200000
    expected = bytes.fromhex(f'083900020010fd{old:02x}670e426d0040303c00ee4eb900252a26'
                             f'083900030010fd{old:02x}67103b7c00010040303c00ee4eb900252a26')
    assert bank1[offset:offset+50] == expected, (hex(addr), bank1[offset:offset+50].hex())
    bank1[offset:offset+50] = cursor_code[index*50:(index+1)*50]

for addr, old, new in ((0x242bba,0x97,0x96), (0x242c9c,0x9d,0x9c)):
    o = addr - 0x200000
    expected = bytes.fromhex("10390010fd") + bytes([old]) + bytes.fromhex("02400070")
    assert bank1[o:o+10] == expected, (hex(addr), bank1[o:o+10].hex())
    bank1[o+5] = new
    bank1[o+9] = 0xf0

# Keep the imported menu's black edge mask in palette 0. Only its MVS
# CREDIT and LEVEL writers use palette 15, supplied by enter.s.
for addr, opcode, tile_base in ((0x20bb70, 0x323c, 0x0500),
                                 (0x20bc14, 0x303c, 0x0300),
                                 (0x20bc2e, 0x0640, 0x0500)):
    offset = addr - 0x200000
    assert bank1[offset:offset+4] == struct.pack('>HH', opcode, tile_base), hex(addr)
    struct.pack_into('>H', bank1, offset+2, tile_base | 0xf000)

open('bank1.bin','wb').write(bank1)
open('reloc.log','w').write('\n'.join(map(str,log)))

"""Construit les banques DM (bank2.bin .. bank5.bin) et la liste des patchs P1 (dm_patches.json).
Chaque banque = copie de la zone haute WHP ; zone des décors WHP 0x2F7800-0x2FFFFF remplacée par 2 stages DM.
Disposition commune : 0x2F7800 palettes (2 x 64), 0x2F8800 code, puis données."""
import sys,json,struct,subprocess
sys.path.insert(0,'/home/claude/scripts'); sys.path.insert(0,'/home/claude/port/dm')
import rd, wh2stage as W
R0,R1=0x2f7800,0x300000
DMPAL,CODE,DATA=0x2f7800,0x2f8800,0x2f9800
# stage WH2 -> id WHP (ordre croissant), 2 par banque
STAGES=[0x12,0x13,0x15,0x16,0x17,0x19,0x1a,0x1c]
IDS={s:0x15+i for i,s in enumerate(STAGES)}
# table WH2 personnage (0..13) -> id WHP du stage DM (même structure de couche que le stage WH2 0x10+i)
lay={rd.L('wh2',0xfecc+s*16):IDS[s] for s in STAGES}
stagetab=bytes(lay[rd.L('wh2',0xfecc+(0x10+i)*16)] for i in range(14))
open('/home/claude/port/dm/stagetab.bin','wb').write(stagetab)
print('table personnage->stage',stagetab.hex())
whphi=open('/home/claude/work/whp_hi.bin','rb').read()
patches=[]; infos=[]
def p1(a,new): patches.append([a,new.hex(),None])
# code panorama (identique pour toutes les banques)
O0,O1=0x20950c,0x2099e2
pano=bytearray(rd.B('wh2',O0,O1-O0))
for o in range(0,len(pano)-6,2):
    if pano[o:o+4]==bytes.fromhex('4a2e300f') and pano[o+4:o+6]==bytes.fromhex('6600'):
        pano[o+4:o+8]=bytes.fromhex('4e714e71')
open('/home/claude/port/dm/pano.bin','wb').write(pano)
# barre unique : constructeur WH2 0x2CAAA-0x2CB41 (après lea $10D000,a0), branches internes vers 0x2CB42 = fin du bloc
open('/home/claude/port/dm/barbuild.bin','wb').write(rd.B('wh2',0x2caaa,0x2cb42-0x2caaa))
# dessins WH2 de la barre -> emplacements vides jamais écrits de la S-ROM WHP (relevé tools/mame/fixtiles.lua)
TOPC=list(range(0x62,0x6b))+list(range(0x80,0x90)); BOTC=[c+0x10 for c in TOPC]
FREE4=[0x406,0x408,0x40b,0x40c,0x41b,0x41c,0x439,0x43d,0x43e,0x43f,0x4a3,0x4a5,0x4aa,0x4ab,0x4ba,0x4bb,0x4c0,0x4c2,0x4c6,0x4c9,0x4d0,0x4d5,0x4d9,0x4dd,0x4eb]
FREEA=[0xa0f,0xa1f,0xa3f,0xa4f,0xa6c,0xa6d,0xa6e,0xa6f,0xa7a,0xa7b,0xa8f,0xa9f,0xaaa,0xaab,0xaac,0xaad,0xaae,0xaaf,0xabf,0xaca,0xacb,0xad0,0xad1,0xad2,0xad3]
tab=bytearray(128)
s1p=[]
for c,t in zip(TOPC,FREE4): tab[c-0x60]=t&0xff; s1p.append((t,0x300+c))
for c,t in zip(BOTC,FREEA): tab[64+c-0x60]=t&0xff; s1p.append((t,0x300+c))
open('/home/claude/port/dm/bartab.bin','wb').write(bytes(tab))
json.dump(s1p,open('/home/claude/port/dm/s1patch.json','w'))
open('/home/claude/port/dm/bcd2asc.bin','wb').write(rd.B('wh2',0xdeac,0xdee4-0xdeac))
syms0=None
for b in range(4):
    bank=bytearray(whphi); bank[R0-0x200000:]=b'\xff'*(R1-R0)
    cur=[DATA]
    def alloc(n,al=2):
        cur[0]=(cur[0]+al-1)&~(al-1); a=cur[0]; cur[0]+=n; assert cur[0]<=R1,'banque pleine'; return a
    def put(a,data): bank[a-0x200000:a-0x200000+len(data)]=data
    put(DMPAL,b'\0'*0x1000)
    pairs=[]
    for k in range(2):
        S=STAGES[2*b+k]; ID=IDS[S]
        L=W.layer(S); P=W.pano(S); src=W.palsrc(S)
        used=sorted((set(rd.B('wh2',a)[0] for a in L['pals'])|set(rd.B('wh2',a)[0] for a in P['pals']))-{0})
        assert len(used)<=63
        remap={old:0xc0+i for i,old in enumerate(used)}; remap[0]=0
        pbase=DMPAL+k*0x800
        for i,old in enumerate(used): put(pbase+32*i, rd.B('wh2',0x1000+src[old]*32,32))
        put(pbase+32*61, rd.B('wh2',0x1000+1*32,32))  # palette 1 de WH2 (barre unique) -> palette 1 en combat DM
        put(pbase+32*62, rd.B('wh2',0x1000+6*32,32))  # palette 6 de WH2 (texte : minuterie DM) -> palette 13 en combat DM
        put(pbase+32*63, b'\0\0'+b'\x80\0'*15)     # 0xFF : ombres des persos WHP -> noir (ombres noires de WH2 ; WHP fait de même sur son stage 9)
        PL=alloc(18); put(PL, struct.pack('>9H',0,0,0x60, 0x60,0x60,0x60, 0xc0,0x400+0x40*k,0x40))
        n=L['end']-L['start']; base=alloc(n); d=bytearray(rd.B('wh2',L['start'],n)); delta=base-L['start']
        for a in range(L['start'],L['streams'][0],2):
            v=rd.L('wh2',a)
            if L['start']<=v<L['end']: d[a-L['start']:a-L['start']+4]=struct.pack('>I',v+delta)
        for a in L['pals']: d[a-L['start']]=remap[d[a-L['start']]]
        for a in L['attrs']:
            assert not d[a-L['start']]&0x40; d[a-L['start']]|=0x40
        put(base,bytes(d))
        ST=alloc(24); put(ST, b''.join(struct.pack('>I',p+delta) for p in L['ptr'])+struct.pack('>HH',L['spr'],rd.W('wh2',L['struct']+22)))
        def pano_copy(srca,n):
            dd=bytearray(rd.B('wh2',srca,n))
            for o in range(0,n,4):
                if dd[o]|dd[o+1]:
                    dd[o+2]=remap[dd[o+2]]; assert not dd[o+3]&0x40; dd[o+3]|=0x40
            return bytes(dd)
        PB=alloc(0x780); put(PB,pano_copy(P['B'],0x780))
        PA=alloc(0x640); put(PA,pano_copy(P['A'],0x640))
        pairs+=[PB,PA]
        fe=rd.L('wh2',0xfecc+S*16+4),rd.L('wh2',0xfecc+S*16+8),rd.L('wh2',0xfecc+S*16+12)
        p1(0x164d6+ID*0x20, struct.pack('>IIII',ST,*fe)+b'\0'*16)
        p1(0x17774+ID*4, struct.pack('>I',PL))
        p1(0x16916+ID, bytes([1]))
        infos.append(dict(wh2=hex(S),id=hex(ID),bank=2+b,palettes=len(used),couche=n))
    TH={l.split()[2]:int(l.split()[0],16) for l in open('/home/claude/port/dmsw.sym') if len(l.split())==3}
    defs=f"--defsym TH_LIFE={TH['th_life']} --defsym TH_DMG={TH['th_dmg']} --defsym TH_TICK={TH['th_tick']} --defsym TH_TINIT={TH['th_tinit']} --defsym TH_BARS={TH['th_bars']} --defsym ID0={IDS[STAGES[2*b]]} --defsym PB0={pairs[0]} --defsym PA0={pairs[1]} --defsym PB1={pairs[2]} --defsym PA1={pairs[3]}"
    subprocess.check_call(f"cd /home/claude/port/dm && m68k-linux-gnu-as -m68000 {defs} -o b2code.o b2code.s && m68k-linux-gnu-ld -e 0 --section-start=.b2={CODE:#x} -o b2code.elf b2code.o && m68k-linux-gnu-objcopy -O binary -j .b2 b2code.elf b2code.bin",shell=True)
    code=open('/home/claude/port/dm/b2code.bin','rb').read(); assert len(code)<=DATA-CODE; put(CODE,code)
    syms={}
    for l in subprocess.check_output('m68k-linux-gnu-nm /home/claude/port/dm/b2code.elf',shell=True).decode().split('\n'):
        p=l.split()
        if len(p)==3 and p[2].startswith('B2_'): syms[p[2]]=int(p[0],16)
    assert syms0 is None or syms==syms0; syms0=syms
    infos[-1]['libre_banque']=R1-cur[0]
    open(f'/home/claude/port/bank{2+b}.bin','wb').write(bank)
open('/home/claude/port/dm/b2syms.txt','w').write(' '.join(f'--defsym {k}={v}' for k,v in syms0.items()))
json.dump(dict(patches=patches,info=infos,ids={hex(k):hex(v) for k,v in IDS.items()}),open('/home/claude/port/dm_patches.json','w'),indent=1)
for i in infos: print(i)

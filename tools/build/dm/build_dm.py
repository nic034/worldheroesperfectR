"""Construit les banques DM (bank2.bin et suivantes) et la liste des patchs P1 (dm_patches.json).
Chaque banque = copie de la zone haute WHP ; zone des décors WHP 0x2F7800-0x2FFFFF remplacée par un ou deux stages DM.
Disposition commune : 0x2F7800 palettes (2 x 64), 0x2F8800 code, puis données."""
import json,struct,subprocess,os
from pathlib import Path
import rd, wh2stage as W
R0,R1=0x2f7800,0x300000
DMPAL,CODE,REFA,DATA=0x2f7800,0x2f8800,0x2fa000,0x2fb000   # REFA : code WH2 relogé (arbitre)
# stage WH2 -> id WHP (ordre croissant), un ou deux par banque
STAGES=[0x12,0x13,0x15,0x16,0x17,0x19,0x1a,0x1c]
GROUPS=[[0x12,0x1c],[0x13],[0x15],[0x16],[0x17,0x1a],[0x19]]
if os.environ.get('WHPR_COMPACT_BANKS') == '1':
    GROUPS[2:4] = [[0x15, 0x16]]                        # Exploding Spike + Jungle, charge utile PROM 8 Mio
BANKOF={s:2+g for g,gr in enumerate(GROUPS) for s in gr}
IDS={s:0x15+i for i,s in enumerate(STAGES)}
# table WH2 personnage (0..13) -> id WHP du stage DM (même structure de couche que le stage WH2 0x10+i)
lay={rd.L('wh2',0xfecc+s*16):IDS[s] for s in STAGES}
stagetab=bytes(lay[rd.L('wh2',0xfecc+(0x10+i)*16)] for i in range(14))
open('dm/stagetab.bin','wb').write(stagetab)
open('dm/banktab.bin','wb').write(bytes(BANKOF[s] for s in STAGES))
print('table personnage->stage',stagetab.hex())
whphi=rd.images('whp')[1]
patches=[]; infos=[]
def p1(a,new): patches.append([a,new.hex(),None])
# code panorama (identique pour toutes les banques)
O0,O1=0x20950c,0x2099e2
pano=bytearray(rd.B('wh2',O0,O1-O0))
for o in range(0,len(pano)-6,2):
    if pano[o:o+4]==bytes.fromhex('4a2e300f') and pano[o+4:o+6]==bytes.fromhex('6600'):
        pano[o+4:o+8]=bytes.fromhex('4e714e71')
open('dm/pano.bin','wb').write(pano)
# barre unique : constructeur WH2 0x2CAAA-0x2CB41 (après lea $10D000,a0), branches internes vers 0x2CB42 = fin du bloc
open('dm/barbuild.bin','wb').write(rd.B('wh2',0x2caaa,0x2cb42-0x2caaa))
# dessins WH2 de la barre -> emplacements vides jamais écrits de la S-ROM WHP (relevé tools/mame/fixtiles.lua)
TOPC=list(range(0x62,0x6b))+list(range(0x80,0x90)); BOTC=[c+0x10 for c in TOPC]
FREE4=[0x406,0x408,0x40b,0x40c,0x41b,0x41c,0x439,0x43d,0x43e,0x43f,0x4a3,0x4a5,0x4aa,0x4ab,0x4ba,0x4bb,0x4c0,0x4c2,0x4c6,0x4c9,0x4d0,0x4d5,0x4d9,0x4dd,0x4eb]
FREEA=[0xa0f,0xa1f,0xa3f,0xa4f,0xa6c,0xa6d,0xa6e,0xa6f,0xa7a,0xa7b,0xa8f,0xa9f,0xaaa,0xaab,0xaac,0xaad,0xaae,0xaaf,0xabf,0xaca,0xacb,0xad0,0xad1,0xad2,0xad3]
tab=bytearray(128)
s1p=[]
for c,t in zip(TOPC,FREE4): tab[c-0x60]=t&0xff; s1p.append((t,0x300+c))
for c,t in zip(BOTC,FREEA): tab[64+c-0x60]=t&0xff; s1p.append((t,0x300+c))
open('dm/bartab.bin','wb').write(bytes(tab))
json.dump(s1p,open('dm/s1patch.json','w'))
open('dm/sndtab.bin','wb').write(rd.B('wh2',0xaa6c,256))   # WH2 0xAA6C : correspondance des sons
import wh2port, trapport, rsmap
# arbitre WH2 0x4F8E6-0x4FEBC (+ WH2 0x2B078, suivi horizontal) : relogé à REFA, identique dans toutes les banques
RA6={0x4137:0x105f06-0x108000, 0x41dc:0x105f0a-0x108000, 0x4146:0x105f07-0x108000, 0x4148:0x105f08-0x108000,
     0x4338:0x105f0c-0x108000, 0x3031:0x3016}
REFEND=0x4febc; X7E=REFA+(REFEND-0x4f8e6)
REFEXT={0x20b9e0:0xf85c, 0x200a30:0x9c46, 0x2b078:X7E, 0xaa26:CODE+0xe0, 0xd96e:0x1375a}
refbin=wh2port.port(0x4f8e6,REFEND,REFA,
    [(0x4f8e6,0x4f978),(0x4f994,0x4fa3e),(0x4fb68,0x4fb74),(0x4fb94,0x4fcaa),(0x4fcb2,0x4fe4c),(0x4fe54,REFEND)],
    [0x4fa3e+4*i for i in range(10)]+[0x4fb74+4*i for i in range(8)],REFEXT,RA6,
    IMM={0x4f994:(b'\x00\x12',bytes([0,IDS[0x12]])),0x4f99c:(b'\x00\x1d',b'\x00\xff')},   # compagnon de l'arbitre : stage WH2 0x12 (id WHP), 0x1D absent
    extra=rd.B('wh2',0x2b078,0x2b09e-0x2b078))
refbin=bytearray(refbin)
for a in (0x4fd24,0x4fd52):     # cmpi.b #$10,$60DB(a2) (joueur dans l'état « compté » de WH2) -> cmpi.b #$FE,CNT
    o=a-0x4f8e6; assert refbin[o:o+6]==bytes.fromhex('0c2a001060db'),refbin[o:o+6].hex()
    refbin[o:o+6]=bytes.fromhex('0c2e00fe')+struct.pack('>h',0x105f06-0x108000)
# vie affichée en DM (WH2 0x36468 -> branche DM 0x364BE) : suit la vraie vie dans les deux sens, 0xFF -> 0, plafond 0xEE
LIFEA=REFA+len(refbin)
lifebin=wh2port.port(0x36468,0x3652a,LIFEA,[(0x36468,0x3652a)],[],{},{},OUTB={0x35de6:LIFEA+(0x3652a-0x36468)},extra=bytes.fromhex('4e75'))
lifebin=bytearray(lifebin); o=0x36480-0x36468
assert lifebin[o-4:o+2]==bytes.fromhex('4a2e41316600')[0:4]+bytes([0x66,lifebin[o+1]]) or lifebin[o]==0x66,lifebin[o-4:o+2].hex()
lifebin[o]=0x60                                  # tst.b $4131 (drapeau DM WH2, absent de WHP) : branche DM toujours prise
lifebin=bytes(lifebin)
refbin+=lifebin
# défilement ligne à ligne du sol (WH2 0x20924E-0x20950C + tables d'ondulation 0x2099E2-0x209A84)
RASA=REFA+len(refbin); RASA+=RASA&1
WAVE=RASA+(0x20950c-0x20924e)
RID={a:a for a in (0x10e900,0x10ea00,0x10ea0a,0x3c0000,0x3c0002,0x3c0006,0x3c0008,0x3c000a,0x3c000c,0x108000,0x10e900)}
RID.update({0x10ea00:0x10ea80,0x10ea0a:0x10ea8a})   # code d'interruption en RAM : 0x10EA06 = variable WHP ($6A06, effacée au temps écoulé)
RID.update({0x2062bc:0x9c64, 0x2099e2:WAVE, 0x209a44:WAVE+(0x209a44-0x2099e2)})
rasbin=bytearray(wh2port.port(0x20924e,0x20950c,RASA,
    [(0x20924e,0x2093aa),(0x2093ae,0x2093e8),(0x2093ee,0x20950c)],[],RID,{},
    OUTB={0x2099e0:WAVE-2},extra=rd.B('wh2',0x2099e2,0x209a84-0x2099e2)))
rasbin[WAVE-2-RASA:WAVE-RASA]=bytes.fromhex('4e75') if False else rasbin[WAVE-2-RASA:WAVE-RASA]
for o in range(0,0x20950c-0x20924e-6,2):        # tests de $300F (sens différent dans WHP) neutralisés, comme pour le panorama
    if rasbin[o:o+4]==bytes.fromhex('4a2e300f') and rasbin[o+4:o+6]==bytes.fromhex('6600'): rasbin[o+4:o+8]=bytes.fromhex('4e714e71')
if len(refbin)&1: refbin+=b'\x00'
floor_loop = slice(0x20941a - 0x20924e, 0x20948c - 0x20924e)
floor_source = Path(__file__).resolve().parents[3] / 'src/asm/raster_floor.s'
assert rasbin[floor_loop] == rd.B('wh2', 0x20941a, floor_loop.stop - floor_loop.start)
subprocess.run(['m68k-linux-gnu-as', '-m68000', '-o', 'raster_floor.o', str(floor_source)], cwd='dm', check=True)
subprocess.run(['m68k-linux-gnu-objcopy', '-O', 'binary', '-j', '.text',
                'raster_floor.o', 'raster_floor.bin'], cwd='dm', check=True)
floor_code = Path('dm/raster_floor.bin').read_bytes()
assert len(floor_code) == floor_loop.stop - floor_loop.start, 'Unexpected raster floor code size'
rasbin[floor_loop] = floor_code
refbin+=bytes(rasbin)
assert len(refbin)<=DATA-REFA,hex(len(refbin))
open('dm/bcd2asc.bin','wb').write(rd.B('wh2',0xdeac,0xdee4-0xdeac))
syms0=None
stage_selector_reference = None
# Images d'objets DM de WH2 (arbitre, chiffres du compte, lettres, bulle BANG!) : même numéro d'image que dans WH2,
# ces numéros pointent vers l'image vide 0x272800 dans WHP. Copiées dans chaque banque DM.
OBJPAL={0x77:(48,0xf0),0x07:(49,0xf1),0x5c:(50,0xf2),0x08:(51,0xf3),0x35:(52,0xf4)}   # palette WH2 -> (case DMPAL, palette WHP en combat DM)
OBJIDS=list(range(0x4ab0,0x4b20,4))+list(range(0x5e48,0x5edc,4))+list(range(0x57f4,0x5800,4))+list(range(0x59c4,0x59d4,4))   # ... + étincelle d'impact des pièges (WH2 0x2C724)
_fr=sorted(set(v for v in (rd.L('wh2',0x295000+i*4) for i in range(0x4000)) if 0x200000<=v<0x300000))
def frame_blob(i,keep=False):   # keep : palette du personnage gardée (même case dans WH2 et WHP : 0x10 + 2 x perso)
    import bisect
    p=rd.L('wh2',0x295000+i); n=_fr[bisect.bisect_right(_fr,p)]-p
    d=bytearray(rd.B('wh2',p,n)); t=d[6]; assert t in (2,3),(hex(i),t)
    if d[8]==0 and d[9]==0: return p,struct.unpack('>I',d[12:16])[0]-p,bytes(d)   # image vide (clignotement)
    if not keep: assert d[8] in OBJPAL,(hex(i),hex(d[8])); d[8]=OBJPAL[d[8]][1]
    assert not d[9]&0x40; d[9]|=0x40
    mp=struct.unpack('>I',d[12:16])[0]; assert p<mp<p+n,(hex(i),hex(mp))
    if t==2:      # entrées 0x80 : changement d'attributs (eor octet bas + palette relative)
        w,h=d[4],d[5]; o=mp-p
        for _ in range(w+1):
            r=h+1
            while r>0:
                b=d[o]
                if b<0x80: o+=2; r-=1
                elif b&0x40: r-=d[o+1]+1; o+=2          # suite de cases vides
                else: assert d[o+1]==0,(hex(i),'palette relative'); o+=4; r-=1
    return p,mp-p,bytes(d)
# Réactions de WH2 aux pièges d'explosion (0x411) et d'éclair (0x412), reprises avec leurs scripts (WH2 0x80000[4*(perso*0x100+état)]).
# WHP : 6 états libres par personnage (classe 0, script de remplissage, aucun test dans le code de WHP) :
#   0xC8/0xC9 vol en flamme (WH2 0x6A/0x7A, phases 0-5), 0xCA/0xCB rebond puis chute (phases 6-9 : l'atterrissage du vol passe par le
#   changement d'état WHP 0x15404, comme l'atterrissage « même état phase 6 » de WH2) ; 0xCE/0xCF électrocution (WH2 0x6B/0x7B, entiers).
# Images WH2 renumérotées dans des numéros libres de WHP. Scripts en tête de la zone de données des banques concernées.
# Son des scripts : commande WH2 0x10 (son WH2) reliée à la commande libre 0xF8 de WHP (b2code.s scr_snd, 0x2F88F4).
SNDCMD=0xf8
assert rd.L('whp',0x1573c+SNDCMD)==0x15d38                      # commande WHP sans effet (1 paramètre)
p1(0x1573c+SNDCMD,struct.pack('>I',CODE+0xf4))
assert rd.W('whp',0x15552+SNDCMD)==0; p1(0x15552+SNDCMD,struct.pack('>H',2))   # table des longueurs de paramètres (parcours de script WHP 0x16098)
OBJPAL[0x2e]=(53,0xf5); OBJPAL[0x2f]=(54,0xf6)                   # flamme, étincelles de l'éclair
_free=[i for i in range(0xdffc,0x8000,-4) if rd.L('whp',0x262800+i)==0x272800 and i not in OBJIDS and i!=0xe57c]
FLAME_SRC=[0x5800,0x5804,0x5808,0x580c]
FLAME_IDS=_free[:4]
SPARK_SRC=[0x5810,0x5814,0x5818,0x581c]                          # objet d'étincelles (WH2 0x28554 = WHP 0x3DF8C, script d'images 0x3E088)
SPARK_BASE=next(i for i in _free[4:] if all(i+4*k in _free and i+4*k not in FLAME_IDS for k in range(4)))   # 4 numéros consécutifs
SPARK_IDS=[SPARK_BASE+4*k for k in range(4)]
SKEL_SRC=[rd.W('wh2',rd.L('wh2',0x80000+4*(c*0x100+0x6b))) for c in range(14)]   # squelette propre à chaque personnage
SKEL_IDS=[i for i in _free if i not in FLAME_IDS+SPARK_IDS][:14]
assert len(set(FLAME_IDS+SPARK_IDS+SKEL_IDS))==22
IMGMAP=dict(zip(FLAME_SRC+SPARK_SRC+SKEL_SRC,FLAME_IDS+SPARK_IDS+SKEL_IDS))
FLAME_STAGES={0x15,0x16}; LIGHT_STAGES={0x19}                     # stades WH2 des coups 0x411 (WHP 0x17, 0x18) et 0x412 (WHP 0x1A)
NCHAR=19                                      # blocs de 0x180 états de WHP (0x59C84 : classes, [0x5D500] : scripts)
SCRT=rd.L('whp',0x5d500)
def whp_entries(a):                           # script WHP : liste des phases (image, attributs, commandes) ; None = boucle
    out=[]
    while True:
        w=rd.W('whp',a)
        if w==0xffff: return out
        if w==0xfffe: out.append(None); a+=4; continue
        if 0xff00<=w<0xfffd: return out                         # changement d'état
        # 0xFFFD : attributs seuls, même disposition qu'une entrée avec image
        attr=rd.L('whp',a+2); a+=6; cmds=[]
        while (w2:=rd.W('whp',a))&0x8000:
            c=(-w2)&0xffff; n=rd.W('whp',0x15552+c)//2           # table des longueurs de WHP
            cmds.append((c,[rd.W('whp',a+2+2*i) for i in range(n)])); a+=2+2*n
        out.append((w,attr,cmds)); a+=2
def wh2_script(ch,st):                        # script WH2 -> entrées (image, attributs, commandes, durée) ou ('BOUCLE',n,ph) / ('FIN',)
    a=rd.L('wh2',0x80000+4*(ch*0x100+st)); out=[]
    while True:
        w=rd.W('wh2',a)
        if w==0xffff: out.append(('FIN',)); return out
        if w==0xfffe: out.append(('BOUCLE',rd.B('wh2',a+2,1)[0],rd.B('wh2',a+3,1)[0])); a+=4; continue
        if w>=0x8000 and w!=0xfffd:                                     # changement d'état : mot suivant = phase:état
            v=rd.W('wh2',a+2); assert v!=0xffff; out.append(('ETAT',v&0xff,v>>8)); return out
        attr=rd.L('wh2',a+2); a+=6; cmds=[]                              # 0xFFFD : attributs seuls (même disposition)
        while (w2:=rd.W('wh2',a))&0x8000:
            c=(-w2)&0xffff; assert c in (8,0xc,0x10,0x24,0x34,0x60),(hex(a),hex(c))
            cmds.append((c,rd.W('wh2',a+2))); a+=4
        out.append((w,attr,cmds,rd.W('wh2',a))); a+=2
def enc(ent,land,img=None):
    """entrée WH2 -> WHP. land : état WH2 -> (état WHP, phase WHP) pour la commande 0x60 (WH2 : un mot état:phase ; WHP : deux mots)."""
    if ent[0]=='BOUCLE': return struct.pack('>HBB',0xfffe,ent[1],ent[2])
    if ent[0]=='FIN': return b'\xff\xff'
    if ent[0]=='ETAT': return struct.pack('>HHH',0xfffc,*land(ent[1],ent[2]))   # WHP : marqueur, état, phase
    w,attr,cmds,dur=ent; img=img if img is not None else IMGMAP.get(w,w)
    o=struct.pack('>HI',img,attr)
    for c,p in cmds:
        if c==0x10: o+=struct.pack('>HH',(-SNDCMD)&0xffff,p); continue          # son WH2 tel quel
        o+=struct.pack('>H',(-c)&0xffff)
        if c==0x60: o+=struct.pack('>HH',*land(p>>8,p&0xff))
        else: o+=struct.pack('>H',p)                                         # 8, 0xC (mêmes tables), 0x24, 0x34 (mêmes routines)
    return o+struct.pack('>H',dur)
GETUP=lambda s,ph: (0x1c,0) if (s,ph)==(0x1a,0) else None                  # relevé : WH2 0x1A = WHP 0x1C (paire WH2 0x72 / WHP 0xB8)
def fall_imgs(ch):                            # images de chute de l'état WHP 0xB8 (phases 4 et 5) ; égales à celles de WH2 pour les persos 0-13
    b8=whp_entries(rd.L('whp',SCRT+4*(ch*0x180+0xb8))); return (b8[4][0],b8[5][0])
FLAME_ST={0x6a:0xc8,0x7a:0xc9}; FLAME_LAND={0x6a:0xca,0x7a:0xcb}; LIGHT_ST={0x6b:0xce,0x7b:0xcf}
def flame_scripts(ch):
    """flamme : personnages 14-18 (absents de WH2) : modèle du perso 0 de WH2 avec leurs propres images de chute."""
    fall=fall_imgs(ch); res={}
    for st in (0x6a,0x7a):
        e=wh2_script(ch if ch<14 else 0,st)
        assert e[5]==('BOUCLE',0,1) and e[9]==('BOUCLE',0,8) and e[10]==('FIN',),e
        if ch<14: assert (e[7][0],e[8][0])==fall,(ch,hex(e[7][0]),hex(e[8][0]),[hex(x) for x in fall])
        land=lambda s,ph,st=st: (FLAME_LAND[st],0) if (s,ph)==(st,6) else GETUP(s,ph)
        res[FLAME_ST[st]]=b''.join(enc(x,land) for x in e[:5])+bytes.fromhex('fffe0001ffff')
        res[FLAME_LAND[st]]=enc(e[6],land)+enc(e[7],land,fall[0])+enc(e[8],land,fall[1])+bytes.fromhex('fffe0002ffff')
    return res
def light_scripts(ch):
    """éclair : script WH2 entier (atterrissages « même état, phase n »). Personnages 14-18 : pas de squelette dans WH2,
    ils gardent la réaction d'éclair de WHP (pointeurs vers leurs scripts 0xBE/0xBF, classe 27)."""
    if ch>=14: return {}
    fall=fall_imgs(ch); res={}
    for st in (0x6b,0x7b):
        e=wh2_script(ch,st)
        assert e[-1]==('FIN',) and e[-2][0]=='BOUCLE' and {x[0] for x in e[-4:-2]}<=set(fall),(ch,hex(st))   # images de chute de WH2 (mêmes numéros dans WHP), gardées telles quelles
        land=lambda s,ph,st=st: (LIGHT_ST[st],ph) if s==st else GETUP(s,ph)   # « même état, phase n » (n = 4 ou 8 selon le perso)
        res[LIGHT_ST[st]]=b''.join(enc(x,land) for x in e)
    return res
def block(scripts):                           # scripts dédoublonnés -> (octets, {script: décalage})
    blk=bytearray(); off={}
    for d in scripts:
        for s in d.values():
            if s not in off: off[s]=len(blk); blk+=s
    return bytes(blk),off
FLAME=[flame_scripts(ch) for ch in range(NCHAR)]; FLAMEBLK,FLAMEOFF=block(FLAME)
LIGHT=[light_scripts(ch) for ch in range(NCHAR)]; LIGHTBLK,LIGHTOFF=block(LIGHT)
for ch in range(NCHAR):                       # P1 : classe et pointeur de script de chaque nouvel état
    filler=rd.L('whp',SCRT+4*(ch*0x180+0xcc))
    def setst(st,cls,ptr):
        i=ch*0x180+st
        assert rd.B('whp',0x59c84+i,1)[0]==0 and rd.L('whp',SCRT+4*i) in (filler,rd.L('whp',SCRT+4*(ch*0x180+0xd0))),(ch,hex(st))
        p1(0x59c84+i,bytes([cls])); p1(SCRT+4*i,struct.pack('>I',ptr))
    c12=rd.B('whp',0x59c84+ch*0x180+0xb8,1)[0]                      # classe de l'état WHP 0xB8 (projection en l'air)
    for st,s in FLAME[ch].items(): setst(st,c12,DATA+FLAMEOFF[s])
    if LIGHT[ch]:
        for st,s in LIGHT[ch].items(): setst(st,c12,DATA+LIGHTOFF[s])
    else:
        for st,w in ((0xce,0xbe),(0xcf,0xbf)): setst(st,rd.B('whp',0x59c84+ch*0x180+w,1)[0],rd.L('whp',SCRT+4*(ch*0x180+w)))
# objet d'étincelles WHP 0x3DF8C (copie de WH2 0x28554, jamais appelée par les scripts de WHP) : suit les états 0xCE/0xCF et les images renumérotées
for a,old,new in ((0x3dfde,0x6b,0xce),(0x3dfe6,0x7b,0xcf),(0x3e088,0x5810,SPARK_BASE)):
    assert rd.W('whp',a)==old,(hex(a),hex(rd.W('whp',a))); p1(a,struct.pack('>H',new))
print('réactions WH2 : flamme',[hex(i) for i in FLAME_IDS],len(FLAMEBLK),'octets ; éclair',hex(SPARK_BASE),[hex(i) for i in SKEL_IDS],len(LIGHTBLK),'octets')
# Pose d'arrivée au coin neutre pendant le compte (WH2 0x1FD70 : état 0x12, pose propre à chaque personnage, gestionnaire WH2
# 0x2580E = vitesses et déplacements imposés effacés puis garde normale). WHP n'a pas cet état : état libre 0x17 (classe de l'état
# WHP 0), script WH2 0x12 traduit. Personnages 14-18 et perso 0 (images de la pose absentes de WHP) : script de leur garde WHP (état 4). Scripts dans les cases de palettes DM 24-47
# des deux moitiés (inutilisées : 24 palettes au plus par stage), même adresse dans toutes les banques DM.
CORNER_ST=0x17
CORNER={}
for ch in range(NCHAR):
    CORNER[ch]=None
    if ch>=14: continue
    e=wh2_script(ch,0x12)
    if any(x[0] not in ('BOUCLE','FIN','ETAT') and x[0]!=0xfffd and rd.L('whp',0x262800+x[0])==0x272800 for x in e):
        continue                                     # images absentes de WHP (perso 0 : 0x5D8-0x5E0) : garde WHP
    CORNER[ch]=b''.join(enc(x,lambda s,ph: None) for x in e)
# objets de WH2 positionnés pendant le VBL (src/asm/fg.s) : code commun rangé dans les cases de palettes 24-47 de la
# seconde moitié (chargées comme palettes 0xD8-0xEF, inutilisées, comme les scripts du coin de la première moitié)
subprocess.run(['m68k-linux-gnu-as','-m68000','-o','fg.o',str(Path(__file__).resolve().parents[3]/'src/asm/fg.s')],cwd='dm',check=True)
subprocess.run(['m68k-linux-gnu-objcopy','-O','binary','-j','.fg','fg.o','fg.bin'],cwd='dm',check=True)
FGBIN=open('dm/fg.bin','rb').read()
FGADDR=DMPAL+0x800+24*32; FGALLOC,FGVBL,FGALLOCA=FGADDR,FGADDR+2,FGADDR+6
# seconde zone de code commune (.b2x de b2code.s) : suite des cases 24-47 de la seconde moitié, après fg.s
XADDR,XEND=FGADDR+((len(FGBIN)+31)&~31),DMPAL+0x800+48*32
CORNER_ZONES=[[DMPAL+24*32,DMPAL+48*32]]
CORNER_ADDR={}
for ch in range(NCHAR):
    if CORNER[ch] is None: continue
    n=len(CORNER[ch]); n+=n&1
    z=next(z for z in CORNER_ZONES if z[0]+n<=z[1]); CORNER_ADDR[ch]=z[0]; z[0]+=n
for ch in range(NCHAR):
    i=ch*0x180+CORNER_ST
    assert rd.B('whp',0x59c84+i,1)[0]==0,(ch,)
    # classe de l'état WHP 0 (pose d'avant combat, même script que WH2 0x12 pour le perso 1) : gestionnaire 0x348C4, qui garde
    # l'état tant que le combat est arrêté ($4120, cas du compte) puis passe à la garde 0x34932. La classe 1 (garde) repassait
    # aussitôt à l'état 4.
    p1(0x59c84+i,bytes([rd.B('whp',0x59c84+ch*0x180,1)[0] if ch in CORNER_ADDR else rd.B('whp',0x59c84+ch*0x180+4,1)[0]]))
    p1(SCRT+4*i,struct.pack('>I',CORNER_ADDR[ch] if ch in CORNER_ADDR else rd.L('whp',SCRT+4*(ch*0x180+4))))
print('pose au coin WH2 :',sum(len(v) for v in CORNER.values() if v),'octets')
# Projections de WH2 par la scie (0x413, stade WH2 0x13) et les pointes (0x410, stade WH2 0x17), au lieu des scripts natifs WHP
# 0xAE / 0xA8 / 0xB8 (impulsions directes, victime 30 % plus haut et 10 images plus tôt au sol). États libres 0xB3 (sol) et 0xB7 (air),
# même adresse de script dans les banques 3 et 6 : contenu propre à chaque banque (scie ou pointes), placé dans la fin libre de la zone
# REFA puis en tête de la zone de données. Personnages 14-18 (absents de WH2) : passage immédiat à leur état WHP natif, faute de place
# dans la banque 6 (le modèle du perso 0 de WH2 avec leurs images demandait 1,2 Ko de plus).
PROJ_ST=(0xb3,0xb7)
PROJ={0x13:{0xb3:(0x69,0xae),0xb7:(0x72,0xb8)}, 0x17:{0xb3:(0x73,0xa8),0xb7:(0x72,0xb8)}}   # stade WH2 : état WHP -> (état WH2, état WHP natif)
def proj_script(ch,st,w2st,nat):
    if ch>=14: return struct.pack('>HHH',0xfffc,nat,0)          # persos propres à WHP : place insuffisante, réaction native de WHP
    e=wh2_script(ch,w2st)
    out=b''
    land=lambda s,ph: (st,ph) if s==w2st else GETUP(s,ph)
    for k,x in enumerate(e):
        img=None
        if x[0] not in ('BOUCLE','FIN','ETAT') and x[0]!=0xfffd:
            assert rd.L('whp',0x262800+x[0])!=0x272800,(ch,hex(x[0]))     # image WH2 présente sous le même numéro dans WHP
        out+=enc(x,land,img)
    return out
PROJS={S:{(ch,st):proj_script(ch,st,*v) for ch in range(NCHAR) for st,v in d.items()} for S,d in PROJ.items()}
PROJ_ADDR={}; _pa=REFA+len(refbin); _pa+=_pa&1; PROJ_DATA=0    # d'abord la fin libre de la zone REFA (même adresse dans toutes les banques)
for key in [(ch,st) for st in PROJ_ST for ch in range(NCHAR)]:
    n=max(len(d[key]) for d in PROJS.values()); n+=n&1
    if _pa<DATA and _pa+n>DATA: _pa=DATA                      # puis la tête de la zone de données (banques 3 et 6)
    PROJ_ADDR[key]=_pa; _pa+=n
    if _pa>DATA: PROJ_DATA=_pa-DATA
for (ch,st),a in PROJ_ADDR.items():
    i=ch*0x180+st
    assert rd.B('whp',0x59c84+i,1)[0]==0,(ch,hex(st))
    p1(0x59c84+i,bytes([rd.B('whp',0x59c84+ch*0x180+0xb8,1)[0]])); p1(SCRT+4*i,struct.pack('>I',a))
print('projections WH2 (scie, pointes) :',sum(len(v) for v in PROJS[0x13].values()),'+',sum(len(v) for v in PROJS[0x17].values()),'octets ; zone de données utilisée',PROJ_DATA)
source = Path(__file__).resolve().parents[3] / 'src/asm/b2code.s'
raster_safe_returns = os.environ.get('WHPR_RASTER_SAFE_RETURNS', '0')
if raster_safe_returns not in ('0', '1'):
    raise ValueError('WHPR_RASTER_SAFE_RETURNS must be 0 or 1')
raster_defs = ['--defsym', 'RASTER_SAFE_RETURNS=1'] if raster_safe_returns == '1' else []
TH = {l.split()[2]:int(l.split()[0],16) for l in open('dmsw.sym') if len(l.split())==3}
PH = {l.split()[2]:int(l.split()[0],16) for l in open('palhelp.sym') if len(l.split())==3}
for b in range(len(GROUPS)):
    bank=bytearray(whphi); bank[R0-0x200000:]=b'\xff'*(R1-R0)
    cur=[DATA]
    def alloc(n,al=2):
        cur[0]=(cur[0]+al-1)&~(al-1); a=cur[0]; cur[0]+=n
        assert cur[0]<=R1, f'banque pleine {b+2}: {cur[0]:#x} / {R1:#x}'
        return a
    def put(a,data): bank[a-0x200000:a-0x200000+len(data)]=data
    put(DMPAL,b'\0'*0x1000); put(FGADDR,FGBIN); put(REFA,bytes(refbin))
    for ch,a in CORNER_ADDR.items(): put(a,CORNER[ch])
    flame=bool(FLAME_STAGES&set(GROUPS[b])); light=bool(LIGHT_STAGES&set(GROUPS[b]))
    proj=[S for S in PROJ if S in GROUPS[b]]
    assert flame+light+bool(proj)<=1 and len(proj)<=1
    if proj:                                           # projections WH2 : adresses fixées dans la P1
        assert alloc(PROJ_DATA)==DATA if PROJ_DATA else True
        for key,a in PROJ_ADDR.items(): put(a,PROJS[proj[0]][key])
    if flame or light:                                 # scripts de réaction en tête de la zone de données (adresse DATA fixée dans la P1)
        blk=FLAMEBLK if flame else LIGHTBLK
        assert alloc(len(blk))==DATA
        put(DATA,blk)
    pairs=[]; traps=[]; bankids=set()
    shared_fire = GROUPS[b] == [0x15, 0x16]
    box_addresses = {}
    # Cases 55–60 hors palettes d'objets (48–54) et hors texte/ombres (61–63).
    compact_gaps = [[DMPAL + k*0x800 + 55*32, DMPAL + k*0x800 + 61*32] for k in range(2)]
    lookup_address = REFA + len(refbin)
    lookup_limit = lookup_address + 0x20
    # La banque des explosions ne contient pas les projections de la scie ou des pointes.
    compact_ref = [lookup_limit, DATA]
    if shared_fire:
        assert flame and not proj and lookup_address % 2 == 0

    def alloc_gap(n, gaps):
        for gap in sorted(gaps, key=lambda gap: gap[1] - gap[0]):
            if gap[0] + n <= gap[1]:
                addr = gap[0]
                gap[0] += n + (n & 1)
                return addr
        return alloc(n)

    def alloc_stage(n):
        return alloc_gap(n, compact_gaps) if shared_fire else alloc(n)

    for k in range(len(GROUPS[b])):
        S=GROUPS[b][k]; ID=IDS[S]
        L=W.layer(S); P=W.pano(S); src=W.palsrc(S)
        TH_=rd.L('wh2',0x2a094+4*S); trap=None; tpals=set()
        if TH_!=0x2a194:                                   # pièges du stage (WH2 0x2A080 / table 0x2A094)
            tb,tc,tids,text,ts3=trapport.stage(TH_)
            tscr=sorted(trapport.scripts); tsites=list(trapport.idsites)
            bad=[hex(i) for i in tids if rd.B('wh2',rd.L('wh2',0x295000+i)+6)[0]!=0]
            def libre(i): return 0<i<0xe000 and rd.L('whp',0x262800+i)==0x272800 and i not in OBJIDS and i not in bankids and i not in IMGMAP.values() and i!=0xe57c
            delta=None
            for dd in sorted(range(-0x2000,0x2000,4),key=abs):     # n° d'images occupés dans WHP : décalage de tout le jeu d'images
                if all(libre(i+dd) for i in tids): delta=dd; break
            if bad or delta is None: print('pièges du stage',hex(S),'non portés (type non géré ou pas de place) :',bad[:6])
            else:
                if delta: print('pièges du stage',hex(S),': images renumérotées de',hex(min(tids)),'à',hex(min(tids)+delta))
                for i in tids: tpals|=trapport.pals0(rd.L('wh2',0x295000+i))
                bankids.update(i+delta for i in tids)
                trap=(tb,tc,tids,ts3,delta,tscr,tsites)
        COMP=sorted(set(rd.W('wh2',0x4f978+2*i) for i in range(14))) if S==0x12 else []   # compagnon de l'arbitre (WH2 0x4F936, images 0x2900-0x2934, type 0)
        for i in COMP: tpals|=trapport.pals0(rd.L('wh2',0x295000+i))
        used=sorted((set(rd.B('wh2',a)[0] for a in L['pals'])|set(rd.B('wh2',a)[0] for a in P['pals'])|tpals)-{0})
        assert len(used)<=24                     # cases 24-47 : scripts de la pose au coin ; 48-60 : palettes d'objets (OBJPAL)
        remap={old:0xc0+i for i,old in enumerate(used)}; remap[0]=0
        pbase=DMPAL+k*0x800
        if shared_fire:
            compact_gaps.append([pbase + len(used)*32, pbase + 23*32])
        for i,old in enumerate(used): put(pbase+32*i, rd.B('wh2',0x1000+src[old]*32,32))
        put(pbase+32*61, rd.B('wh2',0x1000+1*32,32))  # palette 1 de WH2 (barre unique) -> palette FIX E en combat DM
        put(pbase+32*62, rd.B('wh2',0x1000+6*32,32))  # palette 6 de WH2 (texte : minuterie DM) -> palette 13 en combat DM
        put(pbase+32*63, b'\0\0'+b'\x80\0'*15)     # 0xFF : ombres des persos WHP -> noir (ombres noires de WH2 ; WHP fait de même sur son stage 9)
        PL=alloc_stage(18); put(PL, struct.pack('>9H',0,0,0x60, 0x60,0x60,0x60, 0xc0,0x400+0x40*k,0x40))
        n=L['end']-L['start']; base=alloc(n); d=bytearray(rd.B('wh2',L['start'],n)); delta=base-L['start']
        for a in range(L['start'],L['streams'][0],2):
            v=rd.L('wh2',a)
            if L['start']<=v<L['end']: d[a-L['start']:a-L['start']+4]=struct.pack('>I',v+delta)
        for a in L['pals']: d[a-L['start']]=remap[d[a-L['start']]]
        for a in L['attrs']:
            assert not d[a-L['start']]&0x40; d[a-L['start']]|=0x40
        put(base,bytes(d))
        ST=alloc_stage(24); put(ST, b''.join(struct.pack('>I',p+delta) for p in L['ptr'])+struct.pack('>HH',L['spr'],rd.W('wh2',L['struct']+22)))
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
        for i in COMP:                                     # images du compagnon (type 0 -> type 2, palettes du stage)
            assert rd.L('whp',0x262800+i)==0x272800,hex(i)
            p=rd.L('wh2',0x295000+i); w_,h_,cells,_=trapport.decode0(p); hd,mp=trapport.encode2(p,w_,h_,cells,remap)
            a=alloc(16+len(mp)); put(a,hd+struct.pack('>I',a+16)+mp); put(0x262800+i,struct.pack('>I',a))
        if trap:
            tb,tc,tids,ts3,delta,tscr,tsites=trap
            for i in tids:                                 # images des pièges (type 0 converties en type 2), n° WH2 + delta
                p=rd.L('wh2',0x295000+i)
                assert rd.B('wh2',p+6)[0]==0,('type non géré',hex(i))
                w_,h_,cells,_=trapport.decode0(p); hd,mp=trapport.encode2(p,w_,h_,cells,remap)
                size = 16 + len(mp)
                a=alloc_stage(size)
                put(a,hd+struct.pack('>I',a+16)+mp); put(0x262800+i+delta,struct.pack('>I',a))
            if shared_fire:
                # Boîte privée commune à la plage continue des images offensives.
                # 0x260000+image peut chevaucher la table native des sprites de WHP.
                box_base = 0x260000
                old_lookup = bytes.fromhex('45f90026000024727000')
                call_sites = [pc for start, end in tc for pc in range(start, end - 8, 2)
                              if rd.B('wh2', pc, 10) == old_lookup]
                if call_sites:
                    attack_frames = []
                    for frame in tids:
                        original_ptr = rd.L('wh2', 0x260000 + frame)
                        box = rd.B('wh2', original_ptr, 8) if 0x200000 <= original_ptr < 0x300000 else bytes(8)
                        if any(box):
                            attack_frames.append((frame + delta, box))
                    attack_frames.sort()
                    first, attack_box = attack_frames[0]
                    last = attack_frames[-1][0]
                    assert attack_frames == [(frame, attack_box) for frame in range(first, last + 1, 4)]
                    for box in (attack_box, bytes(8)):
                        box_addresses[box] = alloc_stage(8)
                        put(box_addresses[box], box)
                    lookup_table = struct.pack('>HHII', first, last, box_addresses[attack_box], box_addresses[bytes(8)])
                    table_addr = alloc_stage(len(lookup_table))
                    put(table_addr, lookup_table)
            else:
                mn,mx=min(tids),max(tids); zb=alloc(8); put(zb,b'\0'*8)
                tbox=alloc(mx-mn+4)                            # boîtes WH2 0x260000[image] des images de pièges
                for i in range(mn,mx+4,4):
                    bp=rd.L('wh2',0x260000+i); e=zb
                    if i in tids and 0x200000<=bp<0x300000: e=alloc(8); put(e,rd.B('wh2',bp,8))
                    put(tbox+i-mn,struct.pack('>I',e))
                mn+=delta
                box_base = (tbox-mn)&0xffffffff
            size=sum(e-s for s,e in tb)+2*len(tb)
            tdst=alloc_gap(size, [compact_ref]) if shared_fire else alloc(size)
            if shared_fire and tdst < DATA and compact_ref not in compact_gaps:
                compact_gaps.append(compact_ref)
            TEXT={0xaa26:CODE+0xe0,0xd316:0x13102,0xd3c8:0x131b4,0x200a30:0x9c46,0x20410c:CODE+0xec,0x20b4a2:FGALLOC,
                  0x20b3ca:FGALLOCA,0x20b9e0:0xf85c,0x295000:0x262800,0x260000:box_base,0x2c724:CODE+0xf0,0x2c692:CODE+0xe4,0x2c71c:CODE+0xe4,0x2c794:CODE+0xe8,0x2a05e:CODE+0xe8,0x2be3c:CODE+0xe8,
                  0x20b242:None}
            blob,mm=wh2port.port_multi(tb,tdst,{k_:v for k_,v in TEXT.items() if v is not None} | {0x20b242:None} if False else {k_:v for k_,v in TEXT.items() if v is not None},
                {0x300f:0x105f03-0x108000},tc,STUB={0x2c724:CODE+0xf0,0x2c692:CODE+0xe4,0x2c71c:CODE+0xe4,0x2c794:CODE+0xe8,0x2a05e:CODE+0xe8,0x2be3c:CODE+0xe8})
            blob=bytearray(blob)
            if shared_fire:
                # lea 0x260000,a2 ; movea.l (a2,d7.w),a2 -> lea table,a2 ; bsr.w recherche
                assert len(call_sites) == blob.count(old_lookup) == blob.count(struct.pack('>I', box_base)), hex(S)
                for pc in call_sites:
                    addr = mm(pc)
                    offset = addr - tdst
                    assert blob[offset:offset+10] == old_lookup
                    blob[offset:offset+10] = struct.pack('>HIHh', 0x45f9, table_addr, 0x6100,
                                                         lookup_address - (addr + 8))
            if delta:                                  # renumérotation : bases des scripts 0xD316 et immédiats cmpi/move #image,$8(aX)
                for d in tscr:
                    o=mm(d)-tdst; w=struct.unpack('>H',blob[o:o+2])[0]; blob[o:o+2]=struct.pack('>H',w+delta)
                for a_ in tsites:
                    o=mm(a_)+2-tdst; w=struct.unpack('>H',blob[o:o+2])[0]; assert w in tids,hex(w); blob[o:o+2]=struct.pack('>H',w+delta)
            for d in ts3:                              # scripts 0xD3C8 -> format WHP 0x131B4
                o=mm(d)-tdst
                for k in range(1,64):
                    w=struct.unpack('>H',blob[o+2*k:o+2*k+2])[0]
                    if w==0xffff: break
                    if (w&0xf000)==0x8000: blob[o+2*k:o+2*k+2]=struct.pack('>H',0xf000|(w&0xfff)); break
                    if trapport.blank(w): blob[o+2*k:o+2*k+2]=struct.pack('>H',0xe57c)   # image vide de WH2 -> image vide WHP
                    else: assert w in tids,hex(w); blob[o+2*k:o+2*k+2]=struct.pack('>H',w+delta)
            assert rd.L('whp',0x262800+0xe57c)==0x272800
            assert len(blob)<=size; put(tdst,bytes(blob)); traps.append(mm(TH_))
        else: traps.append(0)
        infos.append(dict(wh2=hex(S),id=hex(ID),bank=2+b,palettes=len(used),couche=n))
    for i in OBJIDS:
        p,mo,blob=frame_blob(i); a=alloc(len(blob)); blob=bytearray(blob); blob[12:16]=struct.pack('>I',a+mo); put(a,bytes(blob))
        put(0x262800+i, struct.pack('>I',a))
    for src in (FLAME_SRC if flame else SPARK_SRC+SKEL_SRC if light else []):
        p,mo,blob=frame_blob(src,src in SKEL_SRC); a=alloc(len(blob)); blob=bytearray(blob); blob[12:16]=struct.pack('>I',a+mo); put(a,bytes(blob))
        put(0x262800+IMGMAP[src], struct.pack('>I',a))
    for k in range(2):
        for wp,(slot,dst) in OBJPAL.items(): put(DMPAL+k*0x800+32*slot, rd.B('wh2',0x1000+wp*32,32))
    # Attaques système WHP (index 19). Les états WH2 sol/air (0x34126/0x341A6)
    # sont adaptés aux scripts natifs de WHP. Les tables de la banque normale restent intactes.
    rt = rd.L('whp', rd.L('whp', 0x2000a0) + 19*4)
    dt = rd.L('whp', rd.L('whp', 0x2000bc) + 19*4)
    ground_table = rd.L('whp', rd.L('whp', 0x2000a8) + 19*4)
    air_table = rd.L('whp', rd.L('whp', 0x2000ac) + 19*4)
    trap_states = (
        PROJ_ST if 0x17 in GROUPS[b] else (0xa8, 0xb8),  # 0x410 : pointes -> projection de WH2 (WH2 0x73/0x72 ; WHP 0xA8/0xB8 ailleurs)
        (0xc8, 0xc9) if flame else (0xc6, 0xc7),  # 0x411 : explosion -> flamme de WH2 (WH2 0x6A/0x7A ; WHP 0xC6/0xC7 hors stades à explosions)
        (0xce, 0xcf) if light else (0xbe, 0xbf),  # 0x412 : éclair -> électrocution de WH2 (WH2 0x6B/0x7B ; WHP 0xBE/0xBF hors stade à éclair)
        PROJ_ST if 0x13 in GROUPS[b] else (0xae, 0xb8),  # 0x413 : scie -> projection de WH2 (WH2 0x69/0x72 ; WHP 0xAE/0xB8 ailleurs)
    )
    for sub, (ground, air) in enumerate(trap_states, 0x10):
        offset = 2 * sub
        put(rt + offset, rd.B('wh2', 0x340a6 + offset, 2))
        put(dt + offset, struct.pack('>H', 0x10))
        assert rd.W('whp', ground_table + offset) == 0xa0
        assert rd.W('whp', air_table + offset) == 0xb4
        put(ground_table + offset, struct.pack('>H', ground))
        put(air_table + offset, struct.pack('>H', air))
    # intro « DEATH MATCH » de WH2 (lettres puis FIGHT!) : WH2 0x1A19A (contrôleur) + 0x1A8CC-0x1AB7C (lettres), fermeture du code
    IB=[(0x19f24,0x19f26),(0x19f2e,0x19f34),(0x1a19a,0x1a504),(0x1a8cc,0x1ab7c),(0x1b4d4,0x1b4d8),(0x1b8a8,0x1b8bc)]
    idst=alloc(sum(e-s for s,e in IB)+2*len(IB))
    iblob,im=wh2port.port_multi(IB,idst,{0xaa26:CODE+0xe0,0xd426:0x13218,0xdcb6:0x13ab0,0xdccc:0x13ac6,0x20b9e0:0xf85c,0x20ba48:0xf8c6},
        {0x4338:0x105f0c-0x108000,0x422f:0x105f70-0x108000},IB,
        IMM={a:(bytes.fromhex('0008'),bytes.fromhex('00f3')) for a in (0x1a99e,0x1a9e0,0x1aa22,0x1aa64,0x1aaa6,0x1aae8)})   # FIGHT! : palette $20 = 8 (WH2) -> 0xF3 (palette 8 de WH2 en DM)
    put(idst,iblob); INTROW=im(0x1a19a)
    # fin de combat DM : texte de résultat de WH2 (0xC926 : YOU LOSE / 1P WIN / 2P WIN / PERFECT / DRAW GAME, lettres 0x1AB7C-0x1B4D8)
    RB=[(0xc926,0xc9d8),(0x19f24,0x19f26),(0x19f2e,0x19f34),(0x1ab7c,0x1b4d8),(0x1b8a8,0x1b8bc)]
    rdst=alloc(sum(e-s for s,e in RB)+2*len(RB))
    rblob,rm=wh2port.port_multi(RB,rdst,{0xdcb6:0x13ab0,0xdccc:0x13ac6,0x20b9e0:0xf85c,0x20ba48:0xf8c6,0x1cbd6:CODE+0xe8},
        {0x4162:0x3055,0x4123:0x105f71-0x108000,-0x1fd1:-0x1ff5,-0x1ed1:-0x1ef5},RB)
    rblob=bytearray(rblob)
    for k in range(4):                                  # table de saut 0xC940 (vainqueur $4130)
        o=rm(0xc940+4*k)-rdst; rblob[o:o+4]=struct.pack('>I',rm(rd.L('wh2',0xc940+4*k)))
    o=rm(0x1b10e)-rdst; rblob[o:o+4]=bytes.fromhex('70ff4e75')   # recherche d'objet à tuer si plus de place (cadres WH2) : neutralisée
    put(rdst,bytes(rblob)); RESTXT=rm(0xc926)
    rwin=alloc(0x12232-0x12104+2); put(rwin,rd.B('whp',0x12104,0x12232-0x12104)+b'\x4e\x75'); RESWIN=rwin   # WHP 0x12104 sans le texte WHP
    # bonus de fin de combat de WH2 (0xCAC0 : NO BONUS / LIFE / TIME / TOTAL, ajout au score) ; chaînes 0xCD5C-0xCD81
    BB=[(0xcac0,0xcd84),(0xdeac,0xdee4)]
    bdst=alloc(sum(e-s for s,e in BB)+4)
    bblob,bm=wh2port.port_multi(BB,bdst,{0xaa26:CODE+0xe0,0xdfee:0x13e20,0xe020:0x13ec0,0x200384:0x953a,0x2003ae:0x955e},
        {0x4131:0x105f02-0x108000,0x4123:0x105f71-0x108000,0x41dc:0x105f72-0x108000,0x41dd:0x105f73-0x108000,0x4108:0x105f04-0x108000,
         -0x1ff0:-0x1800,-0x1ef0:-0x1700},[(0xcac0,0xcd5c),(0xdeac,0xdee4)],STUB={0xbfba:CODE+0xe8})
    assert bblob[bm(0xcd68)-bdst:bm(0xcd68)-bdst+8]==b'NO BONUS'
    # La routine WH2 0xCD34 teste les boutons maintenus et accélère le décompte.
    # Renvoyer Z=1 pour garder un seul pas par image dans le bonus Death Match.
    bblob=bytearray(bblob)
    o=bm(0xcd34)-bdst
    assert bblob[o:o+6]==bytes.fromhex('082e0000340e')
    bblob[o:o+6]=bytes.fromhex('72004e754e71')           # moveq #0,d1 ; rts ; nop
    put(bdst,bblob); BONW=bm(0xcac0)
    defs=f"--defsym SHARED_FIRE={int(shared_fire)} --defsym RASTER_COMPRESSED={int(0x16 in GROUPS[b])} --defsym FGALLOC={FGALLOC} --defsym FGVBL={FGVBL} --defsym TH_LIFE={TH['th_life']} --defsym TH_DMG={TH['th_dmg']} --defsym TH_TICK={TH['th_tick']} --defsym TH_TINIT={TH['th_tinit']} --defsym TH_BARS={TH['th_bars']} --defsym ID0={IDS[GROUPS[b][0]]} --defsym REFE={REFA} --defsym TRAP0={traps[0]} --defsym TRAP1={(traps+[0])[1]} --defsym LIFEA={LIFEA} --defsym RASI={RASA} --defsym RASB={RASA+0x2093f2-0x20924e} --defsym RASC={RASA+0x2094b2-0x20924e} --defsym PB0={pairs[0]} --defsym PA0={pairs[1]} --defsym PB1={(pairs+pairs)[2]} --defsym PA1={(pairs+pairs)[3]} --defsym INTROW={INTROW} --defsym RESTXT={RESTXT} --defsym RESWIN={RESWIN} --defsym BONW={BONW} --defsym THBON={TH['th_bon']} --defsym THCIN={TH['th_cin']} --defsym HRF={PH['h_rf']}"
    open('dm/rsmap.inc','w').write(rsmap.emit()); open('dm/rsmapd.inc','w').write(rsmap.emit_data())
    subprocess.run(['m68k-linux-gnu-as', '-m68000', *defs.split(), *raster_defs, '-o', 'b2code.o', str(source)], cwd='dm', check=True)
    subprocess.run(['m68k-linux-gnu-ld', '-e', '0', f'--section-start=.b2={CODE:#x}', f'--section-start=.b2x={XADDR:#x}', f'--section-start=.fire_lookup={lookup_address:#x}', '-o', 'b2code.elf', 'b2code.o'], cwd='dm', check=True)
    subprocess.run(['m68k-linux-gnu-objcopy', '-O', 'binary', '-j', '.b2', 'b2code.elf', 'b2code.bin'], cwd='dm', check=True)
    code=open('dm/b2code.bin','rb').read(); assert len(code)<=REFA-CODE; put(CODE,code)
    nm={l.split()[2]:int(l.split()[0],16) for l in subprocess.check_output(['m68k-linux-gnu-nm','dm/b2code.elf'],text=True).splitlines() if len(l.split())==3}
    # Fixed P1 helper tail-jumps into these bank-local continuations.
    assert (nm['cpu_getup_skip'], nm['cpu_getup_human'], nm['cpu_getup_up']) == (0x2f98dc, 0x2f9bc4, 0x2f9bf4)
    stage_selector = code[nm['B2_STAGE']-CODE:nm['stage_selector_end']-CODE]
    assert stage_selector
    if stage_selector_reference is None:
        stage_selector_reference = stage_selector
    # Stages 0x17/0x18 use bank-local raster classifiers. Before changing banks,
    # restore the native classifier at the same address in every combat bank.
    # This substitution is length-neutral so all following symbols stay fixed.
    expected_selector = bytearray(stage_selector_reference)
    if IDS[GROUPS[b][0]] in (0x17, 0x18):
        assert expected_selector[4:10] == bytes.fromhex('42ae df7a 7000')
        expected_selector[4:10] = bytes.fromhex('3d7c 9e3e 6b0e')
    assert stage_selector == expected_selector, 'Unexpected DM stage selector bytes'
    rsm=rsmap.decode({a:code[nm[f'rsm{a:x}']-CODE:] for a,_ in rsmap.regions()})   # cartes relues dans le binaire = plages de rsmap.py
    assert all(rsm.get(pc,0)==rsmap.kind(pc) for pc in range(0x9000,0x10000,2))
    subprocess.run(['m68k-linux-gnu-objcopy', '-O', 'binary', '-j', '.b2x', 'b2code.elf', 'b2x.bin'], cwd='dm', check=True)
    codex=open('dm/b2x.bin','rb').read(); assert len(codex)<=XEND-XADDR; put(XADDR,codex)
    if shared_fire:
        subprocess.run(['m68k-linux-gnu-objcopy', '-O', 'binary', '-j', '.fire_lookup',
                        'b2code.elf', 'fire_lookup.bin'], cwd='dm', check=True)
        lookup = Path('dm/fire_lookup.bin').read_bytes()
        assert 0 < len(lookup) <= lookup_limit - lookup_address
        offset = lookup_address - 0x200000
        assert bank[offset:offset+len(lookup)] == b'\xff' * len(lookup)
        put(lookup_address, lookup)
    syms={}
    for l in subprocess.check_output(['m68k-linux-gnu-nm', 'dm/b2code.elf'], text=True).splitlines():
        p=l.split()
        if len(p)==3 and p[2].startswith('B2_'): syms[p[2]]=int(p[0],16)
    assert syms0 is None or syms==syms0; syms0=syms
    assert bank[0x201ca8-0x200000:0x201cb0-0x200000]==bytes.fromhex('1b406406b02d6407')   # IA WHP : entrée de l'étape de motif
    put(0x201ca8,bytes.fromhex('4ef9')+struct.pack('>I',syms['B2_AIF']))                   # -> filtre de déplacement DM de WH2 (banques DM seulement)
    assert bank[0:6]==bytes.fromhex('4ef900200292')                                        # vecteur IA WHP (appelé par 0x2D042 pour chaque joueur)
    put(0x200000,bytes.fromhex('4ef9')+struct.pack('>I',syms['B2_PIN']))                   # -> IA puis déplacements imposés de WH2 (0x1FCA8)
    infos[-1]['libre_banque']=R1-cur[0]; infos[-1]['libre_code']=REFA-CODE-len(code); infos[-1]['libre_code2']=XEND-XADDR-len(codex)
    open(f'bank{2+b}.bin','wb').write(bank)
assert rd.L('whp',0x17268+4*0x1c)==0x164d4                      # répartiteur d'effets de décor WHP 0x17258 : id 0x1C sans effet
p1(0x17268+4*0x1c,struct.pack('>I',syms0['B2_CAGE']))         # -> cage : défilement vertical de la ville (effet WH2 n° 1)
open('dm/b2syms.txt','w').write(' '.join(f'--defsym {k}={v}' for k,v in syms0.items()) + '\n')
json.dump(dict(patches=patches,info=infos,ids={hex(k):hex(v) for k,v in IDS.items()}),open('dm_patches.json','w'),indent=1)
for i in infos: print(i)

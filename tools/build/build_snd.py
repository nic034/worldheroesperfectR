# Construit M1 étendue (256 Ko) + V-ROM 4 (échantillons WH2 manquants) pour WHP R
# M1 : 0x00000-0x1FFFF pilote de WHP (zone fixe corrigée) ; 0x20000-0x217FF banque 8 (extension : code recopié en RAM,
# tables de commandes et d'échantillons WH2, table des pistes et moteur de rejeu rp.asm) ; 0x21800-0x3FFFF flux musicaux WH2.
import os
import struct
import sys
from pathlib import Path
from zipfile import ZipFile

work = Path(os.environ['WHPR_WORK_DIR'])
d2=(work / 'wh2/057-m1.rom').read_bytes()
v2=(work / 'wh2/057-v1.rom').read_bytes() + (work / 'wh2/057-v2.rom').read_bytes()
with ZipFile(work / 'whp.zip') as source:
    m1 = bytearray(source.read('090-m1.m1'))
    assert len(m1) == 0x20000
    vp = b''.join(source.read(name) for name in ('090-v1.v1', '064-v2.v2', '090-v3.v3'))
CMD2,SMP2=0x644a,0x4c4e
# --- échantillons WH2 -> adresses dans l'espace V de WHP
idx={}
for i in range(0,len(vp),256): idx.setdefault(vp[i:i+256],[]).append(i)
v4=bytearray(b'\x80'*0x200000)   # 0x80 = silence ADPCM-A
pos=0; base=0x600000; newmap={}
smp=bytearray()
reused=added=0
for i in range(256):
    e=d2[SMP2+i*6:SMP2+i*6+6]
    s,en=struct.unpack('<HH',e[:4])
    if en<=s or (en+1)*256>len(v2):
        smp+=e; continue
    data=v2[s*256:(en+1)*256]
    hits=[p for p in idx.get(data[:256],[]) if vp[p:p+len(data)]==data]
    if hits: a=hits[0]; reused+=1
    else:
        key=(s,en)
        if key not in newmap:
            assert pos+len(data)<=len(v4); v4[pos:pos+len(data)]=data; newmap[key]=base+pos; pos+=len(data); added+=1
        a=newmap[key]
    smp+=struct.pack('<HH',a>>8,(a+len(data)-1)>>8)+e[4:6]
assert len(smp)==1536
# --- musique Deathmatch de WH2 (relevés de prepare_captures.sh) : flux en M1 à 0x24000, échantillons en V4
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_music
captures = [work / 'music' / f'wh2_trk_{t}.txt' for t in ('1d', '28', '50', '16')]
for c in captures:
    assert c.exists(), f'relevé musical absent : {c} (lancer prepare_captures.sh)'
MUS0 = 0x21800                  # MAME ne banque que 256 Ko de M1 : flux entre la fin du moteur et 0x40000
streams, tracks, pos = build_music.build([str(c) for c in captures], v2, vp, v4, pos, base, MUS0)
assert MUS0 + len(streams) <= 0x40000, f'flux musicaux trop grands : {len(streams)} octets'
# --- bloc étendu (fichier 0x20000 = banque 8 de la fenêtre 0x8000)
ext=open('ext.bin','rb').read(); assert len(ext)<=0x140, 'ext.bin déborde sur la RAM du rejeu (FD40)'
rp=open('rp.bin','rb').read(); assert 0x1040+len(rp)<=MUS0-0x20000, 'rp.bin déborde sur les flux'
blk=bytearray(MUS0-0x20000)
blk[0:len(ext)]=ext
blk[0x200:0x600]=d2[CMD2:CMD2+1024]
blk[0x600:0xc00]=smp
blk[0xc00:0x1000]=d2[0x680a:0x680a+1024]   # table alternative WH2
assert len(tracks)<=0x40
blk[0x1000:0x1000+len(tracks)]=tracks      # 0x9000 : table des pistes
blk[0x1040:0x1040+len(rp)]=rp              # 0x9040 : moteur de rejeu
# effets SSG de WH2 (commandes 0xEB-0xEE de la table principale : séquence n sur les canaux A et B, voir rp.asm ssgfix)
W=lambda d,a: struct.unpack('<H',d[a:a+2])[0]
def ssg_seq(d,p):
    out=bytearray()
    while True:
        out.append(d[p]); p+=1
        if out[-1]==0xff: return bytes(out)
assert m1[0x622a]==0xff                                   # SSGEND (rpram.inc)
assert m1[0x1f5:0x201]==bytes.fromhex('000801080209020a040a0420') and d2[0x1ef:0x1fb]==bytes.fromhex('00080108020902100' '40a0420')
# masques SSG initiaux (FF10-FF13, FF50-FF53, FF90-FF93) : seul FF53 diffère (WHP 0Ah, WH2 10h) ; ext.asm / rp.asm
SSGT=bytearray(); b2=W(d2,0x2e08)
for cmd in range(0x04,0xef):                              # commandes WH2 préfixées (0x04-0xEE)
    e=d2[CMD2+4*cmd:CMD2+4*cmd+4]
    if e[0]!=0 or not e[1]&0x70 or e[1]&0x0f: continue
    assert e[1]==0x30, (hex(cmd),e.hex())                 # seules les commandes 0xEB-0xEE : canaux A et B
    n=e[2]&0x0f; seqs=[(0x00,ssg_seq(d2,W(d2,b2+2*n))),(0x40,ssg_seq(d2,W(d2,b2+0x20+2*n)))]
    assert sum(len(q) for _,q in seqs)<=64                # SSGBUF
    SSGT+=bytes([cmd,len(seqs)])+b''.join(bytes([ix,len(q)])+q for ix,q in seqs)
SSGT+=b'\0'
assert 0x1040+len(rp)<=0x1600 and 0x1600+len(SSGT)<=MUS0-0x20000
blk[0x1600:0x1600+len(SSGT)]=SSGT                         # 0x9600 : SSG_TAB
m1+=bytes(blk)+streams
m1+=b'\xff'*(0x40000-len(m1))
# --- patches zone fixe
def patch(a,new,old):
    assert m1[a:a+len(old)]==old,(hex(a),m1[a:a+len(old)].hex()); m1[a:a+len(new)]=new
H=bytes.fromhex
L=len(ext)
patch(0x0019,H('cd6701')+H('3e08')+H('1800'),H('00'*7))
patch(0x0021,H('db0b')+H('210080')+H('1800'),H('00'*7))
patch(0x0029,H('1100fc')+H('1804'),H('00'*5))      # -> 0x0031
patch(0x0031,H('01')+struct.pack('<H',L)+H('edb0')+H('1830'),H('00'*7))  # jr 0x0037+0x30 = 0x0069 ... corrigé ci-dessous
patch(0x0069,H('3e02')+H('db0b')+H('c9'),H('00'*5))
patch(0x0128,H('cd1900'),H('cd6701'))
patch(0x046d,H('cd00fc'),H('6f2600'))
patch(0x05ef,H('cd03fc'),H('2a042e'))
# rejeu de la musique WH2 : boucle principale, interruption du timer A, départ d'une musique WHP, commande FF
patch(0x0156,H('cd06fc'),H('cd560e'))
patch(0x0e25,H('cd09fc00000000'),H('2132f834cd420e'))
patch(0x048f,H('ca0cfc'),H('caa504'))
patch(0x0ada,H('0ffc'),H('7e0b'))
# offsets de jr exacts
def jr(at,target):
    off=target-(at+2); assert -128<=off<128; m1[at+1]=off&0xff
jr(0x001e,0x0021); jr(0x0026,0x0029); jr(0x002c,0x0031); jr(0x0036,0x0069)
# Command 03h can execute the IRQ/FF hooks before the ordinary RAM
# extension installation after a BIOS -> cart handoff.
from audio_warm_reset import apply_warm_reset_preload
apply_warm_reset_preload(m1)
open('c/dm-m1.m1','wb').write(bytes(m1))
open('c/dm-v4.v4','wb').write(bytes(v4))
print('M1',hex(len(m1)),'V4 utilisé',hex(pos),'échantillons réutilisés',reused,'ajoutés',added)

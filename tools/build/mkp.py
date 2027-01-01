import json
import os
import struct
import zipfile
from pathlib import Path

from rd import images, word_swap
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"art"))
from roster import apply_roster, portrait_bytes
from apply_gokuu import apply as fix_gokuu_guard
from zeus_ending_fallback import apply_zeus_credits_fallback, apply_ending_bank_handoff

work = Path(os.environ['WHPR_WORK_DIR'])
whp_low, hi = images('whp')
lo = bytearray(whp_low)
H=bytes.fromhex
def patch(a,new,old=None):
    if old is not None: assert lo[a:a+len(old)]==old,(hex(a),lo[a:a+len(old)].hex())
    lo[a:a+len(new)]=new


def balance_combat_bank(bank):
    from quote_margin import quote_bank
    bank = bytearray(quote_bank(bank))
    assert len(bank) == 0x100000
    assert struct.unpack_from('>I', bank, 0xBC)[0] == 0x23645C
    assert struct.unpack_from('>II', bank, 0x3645C + 16 * 4) == (0x23F7DC, 0x24009C)
    changes = {
        # Zeus: standing A, standing C+D, Megaton Punch and standing A+B.
        0x0801: (15, 12), 0x0802: (15, 12),
        0x0805: (24, 19), 0x0806: (38, 29),
        0x081E: (31, 21), 0x081F: (38, 32),
        # NEO-DIO: standing C+D and Ground Saver.
        0x088E: (16, 15), 0x0890: (22, 20),
        0x08A3: (16, 15), 0x08A4: (16, 14), 0x08A5: (36, 30),
    }
    for attack, (original, damage) in changes.items():
        table = 0x3F7DC if attack < 0x0880 else 0x4009C
        offset = table + 2 * (attack & 0x7F)
        assert struct.unpack_from('>H', bank, offset)[0] == original, hex(attack)
        struct.pack_into('>H', bank, offset, damage)
    return bytes(bank)
# USER (BIOS) warm reset: bank latch survives a soft reset. Disable IRQs and clear DM
# before returning to the original startup, which sets SR=0x2000 at 0xD8FE.
# 0x91E0..0x91FF is the zero-filled gap after the fixed jump table, before reset code.
assert lo[0x91da:0x91e0]==H('4ef900010992') and lo[0x9200:0x9204]==H('4e704e70')
reset_hook=H('007c0700 42b900105f00 33fc0000002ffff0 33fc0000003c0006 4e75')
assert len(reset_hook)==0x1c
# 0x91EA switches to bank 0, and 0x91FC restores the saved SR after leaving DM.
patch(0x91e0,reset_hook+H('46df4e75'),bytes(0x20))
patch(0xd8de,H('4eb9000091e04e71'),H('33fc0000003c0006'))
# The MVS credit writer returns through the existing $FA14 raster-safe
# checkpoint. Interrupts stay masked until the shared SR restore at $FA12.
assert lo[0xfa12:0xfa16] == H('46df4e75')
patch(0xfa04, H('600c4e75'), H('46df4e75'))
patch(0x48aee,H('4e714e714e71'),H('086e000030cd'))
c4=open('c4.bin','rb').read(); assert len(c4)<=58 and lo[0x4d766:0x4d76a]==H('4a2e30cd')
patch(0x4d76c,c4)
c5=open('c5.bin','rb').read(); c6=open('c6.bin','rb').read()
assert len(c5)<=58 and len(c6)<=60 and lo[0x4d7b2:0x4d7b6]==H('4a2e30cd') and lo[0x4d7fc:0x4d800]==H('4a2e30cd')
patch(0x4d7b8,c5); patch(0x4d802,c6)
# MVS soft-DIP round time is binary 0..99. Reject out-of-range bytes before
# the stock DIVU/ABCD conversion (0xff would become 0x96). No SRAM writes.
# The title trampoline ends at 0x4d7de; its guarded dead debug tail is 20 bytes.
assert len(c5)==0x26 and lo[0x4d7dc:0x4d7de]==H('4e75')
patch(0x4d7de,H('10390010fd880c0000636304103c00634e75'),H('74167204343c65004eb90000d2d4241f4cdf'))
patch(0x10c00,H('4eb90004d7de'),H('10390010fd88'))
patch(0x1ae24,H('4eb90004d7b8'),H('4eb90000e7aa'))
# Preserve both title exits and explicitly release overlay sprite heights.
patch(0x1ae2e,H('6616'),H('6628'))
patch(0x1ae46,H('4ef90004d802')+H('4e71')*7,H('0c3900030010fdae67d40c2e00ff307466cc4e75'))
patch(0xffc8,H('4eb90004d76c'),H('4eb90001d678'))
c7=open('c7.bin','rb').read()
assert len(c7)<=0x42 and lo[0x4d5cc:0x4d5d2]==H('4a2e30cd673c')
patch(0x4d5cc,c7)
patch(0x1711e,H('4eb90004d5ce'),H('4eb900016b6a'))
# palettes DM : routines de redirection (blocs debug morts) + 8 sites
assert lo[0x4d6d8:0x4d6dc]==H('4a2e30cd') and lo[0x4d872:0x4d876]==H('4a2e30cd')
ph1=open('p1h.bin','rb').read(); ph2=open('p2h.bin','rb').read(); assert len(ph1)<=58 and len(ph2)<=60
patch(0x4d6de,ph1); patch(0x4d878,ph2)
J=lambda a: H('4eb9')+a.to_bytes(4,'big')
patch(0x9308,J(0x4d6de),H('43f81000d2c1')); patch(0xb626,J(0x4d6de),H('43f81000d2c1'))
patch(0xb8da,J(0x4d6f0),H('41f81000d0c0')); patch(0xb934,J(0x4d6f0),H('41f81000d0c0'))
patch(0xd4fe,J(0x4d702),H('43f81000d2c0')); patch(0xd5a6,J(0x4d702),H('43f81000d2c0'))
patch(0xd7ba,J(0x4d878)+H('eb49')+H('4e71')*4,H('41f8100043f900400000eb4941f00000'))
patch(0x11206,J(0x4d890)+H('4e71'),H('45f8100045f21000'))
# The native arena palette sequencer aliases the WHP stage nibble and can
# overwrite imported DM palettes C4/C6 during AES play. DMACT is -$20FE(a6).
# Shorten four in-range branches; insert the guard in the same 32-byte span.
# With DMACT=0 every original condition, register operation and destination is preserved.
patch(0x111cc, H('4a2edf02 6674 4a2e30b0 666e 4aae3040 6766 526e304a 302e304a b06e3048 6558'),
      H('4a2e30b0 66000074 4aae3040 6700006a 526e304a 302e304a b06e3048 6500005a'))
sa=open('dmsw_a.bin','rb').read(); sb=open('dmsw_b.bin','rb').read(); sc=open('dmsw_c.bin','rb').read()
assert lo[0x4d55e:0x4d562]==H('4a2e30cd') and lo[0x4d90a:0x4d90e]==H('4a2e30cd') and lo[0x4d95e:0x4d962]==H('4a2e30cd')
assert len(sa)<=60 and len(sb)<=58 and len(sc)<=58
patch(0x4d564,sa); patch(0x4d910,sb); patch(0x4d966,sc)
SW={l.split()[2]:int(l.split()[0],16) for l in open('dmsw.sym') if len(l.split())==3}
# répartiteur TRAP #15 : vecteur 0xBC (BIOS par défaut 0xC00402 -> trap15) ; sites : jsr X.l -> trap #15 ; .long X
patch(0xbc,SW['trap15'].to_bytes(4,'big'),H('00c00402'))
T=lambda x: H('4e4f')+x.to_bytes(4,'big')
sd=open('dmsw_d.bin','rb').read(); assert len(sd)<=32 and lo[0x4d9f2:0x4d9f8]==H('4a2e30cd6720')
patch(0x4d9f8,sd)                                   # bloc debug mort (saut 0x4D9F6 vers 0x4DA18 conservé)
patch(0x901e,H('4ef9')+SW['tirq'].to_bytes(4,'big'),H('4ef9000092d8'))   # interruption timer
patch(0x9266,T(0x9caa),H('4eb900009caa'))           # VBL : partie VBL du défilement du sol WH2 en DM
patch(0xff2c,T(0x14664),H('4eb900014664'))          # GAME OVER / demande de sauvegarde : ressources WHP en banque 0
# The native Zeus ending at $2011C enters an interactive character-preview
# loop and never reaches the shared credits in an unattended campaign. RTS
# returns to the stock dispatcher at $2007E. Its now-unreachable preview body
# holds a synchronous final-ending bank handoff: the fixed $108F4 call first
# restores bank 0 in Death Match, then runs the selected native fighter ending.
# Normal Game goes directly to that ending. $108FA still calls shared credits;
# neither helper grows P1 or adds Zeus-specific ending art.
apply_zeus_credits_fallback(lo)
apply_ending_bank_handoff(lo)
# Le relais du mode NORMAL conserve les instructions déplacées et leurs drapeaux.
# 0x1AE4C suit le JMP de sortie du titre (14 octets devenus inaccessibles).
patch(0x1ae4c,H('102e30040c0000024e75'),H('4e71')*5)
patch(0xeae8,T(0x1ae4c)+H('4e71'),H('102e30040c000002'))
patch(0x2d088,T(0x16078),H('4eb900016078'))        # mouvement après le script de réaction du personnage
# recadrage contre le mur (WHP 0x4D136) : tst.w $6068(a5) ; beq.s rts ; trap #15 0x4D130 (add.w d0,2(a0) ; rts) ; rts
# en DM : B2_REFR (glisse de WH2 0x3620A sur le décor aquatique) ; sinon 0x4D130, même effet que l'original
patch(0x4d136,H('4a6d6068')+H('6706')+T(0x4d130)+H('4e75'),H('4a6d60686700fa94d16800024e75'))
assert lo[0x4d130:0x4d136]==H('d16800024e75')
for site,x in ((0x100a4,0xd1c2),(0x169d6,0xec60),(0x16a3e,0xebe8),(0x16aa2,0xf334),(0x16b12,0xef9c),(0x16cb0,0xf3ec),(0x10028,0x17c0a),(0x11c96,0x5c4a2),(0x10586,0x4d2c4),(0x171d8,0xf4ca),(0x101fe,0x10efc)):
    patch(site,T(x),H('4eb9')+x.to_bytes(4,'big'))
PH={l.split()[2]:int(l.split()[0],16) for l in open('palhelp.sym') if len(l.split())==3}
patch(0x11de2,T(0x120e0)+H('6aea'),H('4eba02fc6a00fea4'))      # fin de round WHP état 2 : jsr 0x120E0(pc) ; bpl.w -> trap #15 ; bpl.s rts
patch(0x1d1bc,T(PH['h_rf'])+H('4e71'),H('610001f861000328'))   # bsr 0x1D3B6 ; bsr 0x1D4EA -> trap #15 h_rf ; nop
patch(0x1d334,H('237c')+SW['th_ttl'].to_bytes(4,'big')+H('0004'),H('237c0001d33e0004'))
patch(0x103b2,T(SW['th_life'])+H('4e71')*3,H('137c00c0600c137c00c0600d'))
patch(0x3a822,T(SW['th_cin'])+H('6622'),H('4a2e412066000024'))   # tst $4120 ; bne.w -> trap #15 th_cin ; bne.s 0x3A84C
patch(0x11e3a,T(SW['th_bon'])+H('4e71'),H('422e30564eba0c9a'))   # état 4 : clr $3056 ; jsr 0x12ADA(pc) -> trap #15 th_bon ; nop
patch(0x45472,T(SW['th_bars'])+H('4e71'),H('61000054610001f0'))
patch(0x10148,T(SW['th_tinit']),H('1d6e34144109'))
patch(0x11764,T(SW['th_tick'])+H('6600ff46')+H('4e71')*12,H('7001122e4109023c00ef83001d4141091d6e30c530094eba00464a2e41096600ff2e'))
# trap_damage_tail reprend les garde-fous et l'épilogue du calcul de dégâts WHP.
assert lo[0x4d9ae:0x4d9c2] == H('4a2e412066644a2e30c9665e0c2800ff600c6756'), 'garde-fous WHP 0x4D9AE inattendus'
assert lo[0x4da18:0x4da20] == H('422b6a10265f4e75'), 'épilogue WHP 0x4DA18 inattendu'
patch(0x4d9c2,T(SW['th_dmg'])+H('6510604c')+H('1d7c002030b04e75')+H('4e71')*3,H('17416a089328600c650e0c280061600c644450e8607d603e'))
patch(0x4d9ea,T(0x4d9cc),H('1d7c002030b0'))       # K.-O. : éclair de palette WHP ($30B0 = 0x20) ; relais 0x4D9CC (nops morts) ; en DM : aucun (WH2)
for a,new,old in json.load(open('dm_patches.json'))['patches']:
    patch(a,H(new),H(old) if old else None)
fix_gokuu_guard(lo)
# Jack (ID 15), dash LK (state 0x4F / attack 0x072E): add four frames
# to the last recovery phase, preserving hitbox, active timing and damage.
assert lo[0x5d500:0x5d504] == H('0005d52c')
assert lo[0x62a68:0x62a6c] == H('000c4c8a')
assert lo[0xc4cb6:0xc4cca] == H('646404001801ffdc0011ffe0072effa8ff940000')
assert lo[0xc4cfa:0xc4d14] == H('646004000001fff80101ffdc0011ffa8ff94ff780001fffcffff')
patch(0xc4d0e,H('0005'),H('0001'))
# Captain Kidd (ID 11): forward hop landing, state 0x93. Extend the
# finite animation repeat count by five frames; keep takeoff and attacks intact.
assert lo[0x5d500:0x5d504] == H('0005d52c')
assert lo[0x5d52c+4*(10*0x180+0x92):0x5d52c+4*(10*0x180+0x93)] == H('000af878')
assert lo[0xaf8d2:0xaf8f8] == H('382002200001ffdc00110000fffe0705382002200001fff80101fff401010000fffcffffffff')
patch(0xaf8e0,H('0c05'),H('0705'))
# Hanzou (ID 2): four grounded ABC pose scripts share the short first
# phase. Delay the first available dash cancel by four frames in each
# direction; leave normal attacks, damage, hitstun and aerial ABC unchanged.
assert lo[0x5d500:0x5d504] == H('0005d52c')
assert lo[0x5d52c+4*(0x180+0x8f):0x5d52c+4*(0x180+0x95)] == H('00079440000794400007947000079470000794a0000794d2')
for pose in (0x79440,0x79470,0x794a0,0x794d2):
    assert lo[pose:pose+2] in (H('a110'),H('a130'))
    assert lo[pose+6:pose+18] == H('fff0fca9fff80101fff40101')
    patch(pose+18,H('000c'),H('0008'))
# Muscle Power (ID 3), weak Muscle Bomber (state 0x100 / attack 0x0110).
# Extend the first post-hit phase, before cancel eligibility, by four frames.
assert lo[0x5d500:0x5d504] == H('0005d52c')
assert lo[0x5d52c+4*(2*0x180+0x100):0x5d52c+4*(2*0x180+0x101)] == H('000828c8')
assert lo[0x828f8:0x82918] == H('559c10081801ffe00110ffdc0011000155a010080001ff84ffa0ffdc00110005')
patch(0x82916,H('0009'),H('0005'))
# NEO-DIO (ID 18), aerial HK (state 0x8E): use the existing longer
# landing recovery state 0x1A instead of 0x19; preserve all active hits.
assert lo[0x5d52c+4*(17*0x180+0x8e):0x5d52c+4*(17*0x180+0x8f)] == H('000d5e4c')
assert lo[0x5d52c+4*(17*0x180+0x19):0x5d52c+4*(17*0x180+0x1b)] == H('000d44b2000d44ee')
assert lo[0xd5e4c:0xd5e62] == H('b23c08010001fff00035fff000c1ffa0001900000000')
patch(0xd5e5c,H('001a'),H('0019'))
# Ryoko (ID 10), dash crouching MP (state 0x5F / attacks 0x04BD/0x04BE).
# Provisional balance adjustment: four more recovery frames on the last
# phase. The tested dash link is delayed; the regular crouching MP link
# remains possible. The documented infinite itself is not reproduced yet.
assert lo[0x5d52c+4*(9*0x180+0x5f):0x5d52c+4*(9*0x180+0x60)] == H('000a9362')
assert lo[0xa939e:0xa93c2] == H('90f48c001801ffdc0011ffe004be000130cc8c000001fff80101ffdc0011ff980000fffc')
patch(0xa93be,H('0004'),H('0000'))
# The game-level card helper checks REG_STATUS_B bits 4..6. Include
# bit 7 (MVS) so card saves/loads are not offered in arcade mode.
# Do not alter the BIOS backup RAM, the card device or AES card support.
patch(0x15196,H('024000f0'),H('02400070'))
hi=apply_roster(lo,hi)
from cpu_recovery import install_cpu_recovery_fixed
lo=bytearray(install_cpu_recovery_fixed(lo, Path('dm_cpu_recovery.bin').read_bytes()))
zeus_c9,zeus_c10=portrait_bytes(work / "whp.zip", os.getenv("WHPR_ZEUS_PORTRAIT_PNG"))
p1=word_swap(balance_combat_bank(hi)+bytes(lo))
bank1=open('bank1.bin','rb').read()
banks=b''.join(balance_combat_bank(Path(f'bank{n}.bin').read_bytes()) for n in range(2,8))
assert len(banks)==0x600000
p2=word_swap(bank1+banks)
with zipfile.ZipFile(work / 'whp.zip') as src, zipfile.ZipFile('whpdm.zip','w',zipfile.ZIP_DEFLATED) as z:
    for n in src.namelist():
        if n=='090-s1.s1':
            s1=bytearray(src.read(n)); w2s1=(work / 'wh2/057-s1.rom').read_bytes()
            for t,c in json.load(open('dm/s1patch.json'))+json.load(open('ms_s1patch.json')):
                assert s1[t*32:t*32+32]==bytes(32)          # emplacement vide de la S-ROM WHP
                s1[t*32:t*32+32]=w2s1[c*32:c*32+32]
            z.writestr(n,bytes(s1))
        elif n not in ('090-p1.p1', '090-m1.m1'):
            z.writestr(n,src.read(n))
    # C-ROM WH2 élaguées : seules les tuiles de tools/build/dm/wh2_tuiles.txt sont gardées (les autres à zéro), et
    # chaque paire est raccourcie à sa dernière tuile gardée (tailles de hash/neogeo.xml). Tuile t de la paire k :
    # octets (t - 0x8000k) x 64 dans chacun des deux fichiers (chargement load16_byte).
    keep=[tuple(int(x,16) for x in l.split('-')) for l in open(Path(__file__).resolve().parent / 'dm/wh2_tuiles.txt') if l.strip() and l[0]!='#']
    import xml.etree.ElementTree as ET
    hsize={r.get('name'):int(r.get('size'),0) for r in ET.parse(Path(__file__).resolve().parents[2] / 'hash/neogeo.xml').iter('rom')}
    for k in range(3):
        n=hsize[f'wh2-c{2*k+1}.c{2*k+1}']
        assert hsize[f'wh2-c{2*k+2}.c{2*k+2}']==n
        for c in (2*k+1,2*k+2):
            cdat=(work / f'c/wh2-c{c}.c{c}').read_bytes(); out=bytearray(n)   # noms distincts de lo (P1) et src (archive)
            for a,b in keep:
                a=max(a,0x8000*k); b=min(b,0x8000*k+0x7fff)
                if a>b: continue
                o0,o1=(a-0x8000*k)*64,(b-0x8000*k+1)*64; assert o1<=n,('plage gardée au-delà de la taille',hex(a),hex(b))
                out[o0:o1]=cdat[o0:o1]
            z.writestr(f'wh2-c{c}.c{c}',bytes(out))
    z.writestr('dm-c9.c9',(work / 'c/dm-c9.c9').read_bytes()+zeus_c9); z.writestr('dm-c10.c10',(work / 'c/dm-c10.c10').read_bytes()+zeus_c10)
    z.writestr('dm-m1.m1',open('c/dm-m1.m1','rb').read()); z.writestr('dm-v4.v4',open('c/dm-v4.v4','rb').read())
    z.writestr('090-p1.p1',p1); z.writestr('dm-p2.p2',p2)
print('ok')

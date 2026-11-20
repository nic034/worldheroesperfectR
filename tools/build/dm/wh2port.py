"""Copie relogée d'un bloc de code WH2 vers une banque DM de WHP R.
- longs absolus internes au bloc (jsr/jmp/lea/move.l #, tables) : + décalage
- longs absolus externes : table EXT (WH2 -> WHP), sinon erreur
- déplacements d16(a6) : table A6 (variable WH2 -> nouveau déplacement)
- branchements pc-relatifs vers l'extérieur : table OUTB (cible WH2 -> étiquette locale, ex. rts)
- immédiats particuliers : table IMM {adresse instruction: (ancien, nouveau)}"""
import sys,struct,re
sys.path.insert(0,'/home/claude/scripts')
import rd
from capstone import *
md=Cs(CS_ARCH_M68K,CS_MODE_M68K_000|CS_MODE_BIG_ENDIAN)

def port(start,end,dest,code,tables,EXT,A6,OUTB=None,IMM=None,extra=b''):
    """code : plages [s,e) de code ; tables : adresses de longs à reloger ; retourne bytes"""
    OUTB=OUTB or {}; IMM=IMM or {}
    blob=bytearray(rd.B('wh2',start,end-start))+bytearray(extra)
    delta=dest-start
    def rel(v):
        if start<=v<end: return v+delta
        if v in EXT: return EXT[v]
        return None
    seen_a6=set()
    for s,e in code:
        for i in md.disasm(rd.B('wh2',s,e-s),s):
            off=i.address-start; b=bytes(i.bytes)
            # longs absolus
            for m in re.finditer(r'(#)?\$([0-9a-f]{4,8})(\.l)?(?![0-9a-f(])',i.op_str):
                v=int(m.group(2),16)
                if i.mnemonic.startswith(('b','db')) and not i.mnemonic.startswith(('btst','bset','bclr','bchg')):
                    # branchement relatif
                    if not(start<=v<end):
                        assert v in OUTB,('branchement externe',hex(i.address),i.mnemonic,i.op_str)
                        tgt=OUTB[v]; size=i.size
                        if i.mnemonic.endswith('.b'):
                            d=tgt-(dest+off+2); assert -128<=d<128,(hex(i.address),'bra.b trop loin'); blob[off+1]=d&0xff
                        else:
                            d=tgt-(dest+off+2); assert -32768<=d<32768; blob[off+2:off+4]=struct.pack('>h',d)
                    continue
                if 'pc' in i.op_str and not m.group(1): continue
                if len(m.group(2))<5 and not i.mnemonic in ('jsr','jmp'): continue
                nv=rel(v)
                if nv is None:
                    if m.group(1): continue        # immédiat ordinaire (position, etc.)
                    raise Exception(('ref externe',hex(i.address),i.mnemonic,i.op_str))
                pk=struct.pack('>I',v); k=b.find(pk,2)
                if k<0 and v<0x10000:      # jsr abs.w
                    pk=struct.pack('>H',v); k=b.find(pk,2); assert k>0 and nv<0x8000,(hex(i.address),i.op_str)
                    blob[off+k:off+k+2]=struct.pack('>H',nv)
                else:
                    assert k>=2,(hex(i.address),i.op_str); blob[off+k:off+k+4]=struct.pack('>I',nv)
            # variables a6
            for m in re.finditer(r'(-?)\$([0-9a-f]+)\(a6\)',i.op_str):
                v=(-1 if m.group(1) else 1)*int(m.group(2),16)
                if v in A6:
                    pk=struct.pack('>h',v); ks=[k for k in range(2,len(b)-1,2) if b[k:k+2]==pk]
                    assert len(ks)==1,(hex(i.address),i.op_str,ks)
                    blob[off+ks[0]:off+ks[0]+2]=struct.pack('>h',A6[v]); seen_a6.add(v)
            if i.address in IMM:
                old,new=IMM[i.address]; k=b.find(old,2); assert k>=2; blob[off+k:off+k+len(new)]=new
    for t in tables:
        v=rd.L('wh2',t); nv=rel(v); assert nv is not None,hex(t); blob[t-start:t-start+4]=struct.pack('>I',nv)
    return bytes(blob)

def port_multi(blocks,dest,EXT,A6,CODE,IMM=None,STUB=None):
    """blocks : liste de (début, fin) WH2 recopiés bout à bout à partir de dest (alignés sur 2) ;
    CODE : plages de code à analyser (à l'intérieur des blocs) ; les autres octets sont des données.
    Relocalise les longs absolus et recalcule les déplacements pc-relatifs entre blocs.
    STUB : {adresse WH2 externe: adresse de remplacement} pour branchements/appels pc-relatifs hors blocs.
    Retourne (bytes, fonction m(adresse WH2) -> adresse destination)."""
    IMM=IMM or {}; STUB=STUB or {}
    mp=[];cur=dest;blob=bytearray()
    for s,e in blocks:
        if cur&1: blob+=b'\0'; cur+=1
        mp.append((s,e,cur)); blob+=rd.B('wh2',s,e-s); cur+=e-s
    def m(a):
        for s,e,d in mp:
            if s<=a<e: return d+(a-s)
        return None
    def put(a,data):
        o=m(a)-dest; blob[o:o+len(data)]=data
    for s,e in CODE:
        for i in md.disasm(rd.B('wh2',s,e-s),s):
            b=bytes(i.bytes); na=m(i.address); assert na is not None,hex(i.address)
            op=i.op_str; mn=i.mnemonic
            isbr=(mn.startswith(('b','db')) and not mn.startswith(('btst','bset','bclr','bchg')))
            # pc-relatif (branchements, jsr/jmp/lea/move ... (pc))
            mpc=re.search(r'\$([0-9a-f]+)\(pc',op)
            if isbr or mpc:
                if isbr:
                    t=int(re.search(r'\$([0-9a-f]+)$',op).group(1),16)
                else: t=int(mpc.group(1),16)
                nt=m(t)
                if nt is None:
                    assert t in STUB,('cible pc-relative hors blocs',hex(i.address),mn,op); nt=STUB[t]
                if mn.endswith('.b') and isbr:
                    d=nt-(na+2); assert -128<=d<128 and d!=0,(hex(i.address),'bra.b hors portée'); put(i.address+1,bytes([d&0xff]))
                elif mn.startswith('db'):
                    d=nt-(na+2); assert -32768<=d<32768; put(i.address+2,struct.pack('>h',d))
                else:
                    # déplacement 16 bits en +2 (bcc.w, jsr/jmp/lea/pea d16(pc)) ; indexé (d8(pc,Xn)) : en +3
                    if re.search(r'\(pc, ?[ad]\d',op):
                        d=nt-(na+2); assert -128<=d<128,(hex(i.address),'d8(pc,x) hors portée'); put(i.address+3,bytes([d&0xff]))
                    else:
                        d=nt-(na+2); assert -32768<=d<32768,(hex(i.address),op); put(i.address+2,struct.pack('>h',d))
                if not mpc: continue
            for mm in re.finditer(r'(#)?\$([0-9a-f]{4,8})(\.l)?(?![0-9a-f(])',op):
                v=int(mm.group(2),16)
                if len(mm.group(2))<5 and mn not in ('jsr','jmp'): continue
                nv=m(v) if m(v) is not None else EXT.get(v)
                if nv is None:
                    if mm.group(1): continue
                    raise Exception(('ref externe',hex(i.address),mn,op))
                pk=struct.pack('>I',v); k=b.find(pk,2)
                if k<0 and v<0x10000:
                    pk=struct.pack('>H',v); k=b.find(pk,2); assert k>0 and nv<0x8000; put(i.address+k,struct.pack('>H',nv))
                else:
                    assert k>=2,(hex(i.address),op); put(i.address+k,struct.pack('>I',nv))
            for mm in re.finditer(r'(-?)\$([0-9a-f]+)\(a6\)',op):
                v=(-1 if mm.group(1) else 1)*int(mm.group(2),16)
                if v in A6:
                    pk=struct.pack('>h',v); ks=[k for k in range(2,len(b)-1,2) if b[k:k+2]==pk]
                    assert len(ks)==1,(hex(i.address),op,ks); put(i.address+ks[0],struct.pack('>h',A6[v]))
            if i.address in IMM:
                old,new=IMM[i.address]; k=b.find(old,2); assert k>=2; put(i.address+k,new)
    return bytes(blob),m

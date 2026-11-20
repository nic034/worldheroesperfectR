"""Pièges des stages DM de WH2 : fermeture du code d'un gestionnaire de stage, blocs à recopier, images et boîtes."""
import re,sys,struct
sys.path.insert(0,'/home/claude/scripts')
import rd
from closure import load,one
get=load('wh2')
R0,R1=0x2a000,0x2c800
NOBR=('bset','bclr','btst','bchg')
# routines WH2 remplacées (pas de recopie) : cible -> nom de symbole de la banque
REPL={0x2c692:'trap_hit',0x2c71c:'trap_hit',0x2c724:'trap_rts',0x2c794:'trap_rts'}
scripts=set(); scripts3=set(); idsites=[]   # idsites : instructions avec n° d'image immédiat (mot à +2)
def closure(entries):
    code={};ext=set();data=set();todo=list(entries);ids=set();scripts.clear();scripts3.clear();idsites.clear()
    while todo:
        a=todo.pop()
        while R0<=a<R1 and a not in code and a not in REPL:
            i=one(get,a); code[a]=i.size; m=i.mnemonic; op=i.op_str
            mm=re.match(r'#\$([0-9a-f]{3,4}), \$8\(a[0-6]\)',op)
            if mm and m.startswith(('move.w','cmpi.w')):
                ids.add(int(mm.group(1),16)); assert rd.W('wh2',a+2)==int(mm.group(1),16); idsites.append(a)
            for t in re.findall(r'#\$([0-9a-f]{5,6})\b',op):
                t=int(t,16)
                if R0<=t<R1 and re.search(r'\$4\(a[0-6]\)',op): todo.append(t)
            if 'pc' in op and m.startswith(('lea','move','pea')) and not m.startswith('movea.l') :
                t=int(re.search(r'\$([0-9a-f]+)\(pc',op).group(1),16)
                nx=one(get,a+i.size)
                if m.startswith('lea') and nx and nx.mnemonic=='jsr' and re.search(r'\$d316',nx.op_str): scripts.add(t)
                if m.startswith('lea') and nx and nx.mnemonic in ('jsr','jmp') and re.search(r'\$d3c8',nx.op_str): scripts3.add(t)
                data.add(t)
            if m.startswith(('jsr','jmp','bsr','db')) or (m.startswith('b') and not m.startswith(NOBR)):
                mt=re.search(r'\$([0-9a-f]+)(\.l|\(pc\))?$',op)
                if mt and '(a' not in op:
                    t=int(mt.group(1),16)
                    if R0<=t<R1: todo.append(t)
                    else: ext.add(t)
            if m in ('rts','rte') or m.startswith(('jmp','bra')): break
            a+=i.size
    runs=[];s=None;p=None
    for a in sorted(code):
        if s is None: s=a
        elif a!=p: runs.append([s,p]); s=a
        p=a+code[a]
    runs.append([s,p])
    return runs,sorted(data),sorted(ext),ids
def script(a):
    base=rd.W('wh2',a); out=[]
    for k in range(64):
        e=rd.W('wh2',a+4+2*k)
        if e in (0xffff,0xfffe) or (e&0xf000)==0x8000: return base,out,4+2*k+2
        out.append(base+(e&0x7ff)*4)
    raise Exception(hex(a))
def stage(entry):
    runs,data,ext,ids=closure([entry])
    blocks=[tuple(r) for r in runs]
    starts=sorted(r[0] for r in runs)
    for d in data:
        ok=False
        try:
            base,fr,n=script(d)
            ok=d in scripts
        except Exception: pass
        if ok: blocks.append((d,d+n)); ids|=set(fr)
        else:                                   # table de données (pas un script d'animation)
            nxt=min([x for x in starts if x>d]+[d+0x100]); blocks.append((d,min(nxt,d+0x100)))
    s3=sorted(scripts3)
    for d in s3:                              # scripts de WH2 0xD3C8 : n° d'image absolus, saut 0x8xxx (WHP 0x131B4 : 0xFxxx)
        for k in range(1,64):
            w=rd.W('wh2',d+2*k)
            if w==0xffff or (w&0xf000)==0x8000: break
            if not blank(w): ids.add(w)
    blocks.append((0x20b242,0x20b3a6)); blocks+= [(0x2a05e,0x2a060),(0x2be3c,0x2be3e)]   # rts locaux (branchements courts)
    blocks=sorted(set(blocks)); mg=[]
    for s_,e_ in blocks:                     # fusion des blocs qui se chevauchent
        if mg and s_<=mg[-1][1]: mg[-1]=(mg[-1][0],max(mg[-1][1],e_))
        else: mg.append((s_,e_))
    blocks=mg
    code=[tuple(r) for r in runs if tuple(r) not in ((0x2a05e,0x2a060),(0x2be3c,0x2be3e))]+[(0x20b242,0x20b3a6),(0x2a05e,0x2a060),(0x2be3c,0x2be3e)]
    return blocks,code,sorted(ids),ext,s3

def decode0(p):
    """image WH2 de type 0 -> (w,h,cellules[(col,row)] = None ou (tuile20, attrbas4, palette_wh2))"""
    d=rd.B('wh2',p,512); w,h,t=d[4],d[5],d[6]; assert t==0
    P=d[7]; H=d[8]; o=9; lowattr=0; cells={}
    for c in range(w+1):
        for r in range(h+1):
            b=d[o]; o+=1
            if b==0: cells[(c,r)]=None; continue
            if b!=1:
                cells[(c,r)]=(((lowattr>>4)<<16)|(H<<8)|b, lowattr&0xf, P); continue
            d5=d[o]; o+=1
            la=d5; pp=P; hh=H
            if d5&0x40: pp=d[o]; o+=1
            if d5&0x20: hh=d[o]; o+=1
            tl=d[o]; o+=1
            cells[(c,r)]=(((la>>4)<<16)|(hh<<8)|tl, la&0xf, pp)
            if not d5&0x80: lowattr=la; P=pp; H=hh
    return w,h,cells,o
def encode2(p,w,h,cells,palmap):
    """-> image WHP de type 2 (en-tête + carte), carte à l'offset 16. palmap : palette WH2 -> palette WHP"""
    def tile20(t): return (t&0x1ffff)+0x40000
    full=[(tile20(v[0]),v[1],palmap[v[2]]) for v in cells.values() if v]
    bt=min(t&0xffff for t,_,_ in full); bh=(full[0][0]>>16); bpal=full[0][2]
    battr=(bpal<<8)|(bh<<4)
    m=bytearray(); cur=battr
    for c in range(w+1):
        r=0
        while r<=h:
            v=cells[(c,r)]
            if v is None:
                n=1
                while r+n<=h and cells[(c,r+n)] is None: n+=1
                m+=bytes([0xc0,n-1]); r+=n; continue
            t,fl,pal=tile20(v[0]),v[1],palmap[v[2]]
            want=(pal<<8)|((t>>16)<<4)|fl
            off=(t&0xffff)-bt; assert 0<=off<0x8000,(hex(p),hex(t))
            if want!=cur:
                eor=(want^battr)&0xff; assert not eor&0x80
                m+=bytes([0x80|eor,(pal-bpal)&0xff])+struct.pack('>H',off); cur=want
            else: m+=struct.pack('>H',off)
            r+=1
    hdr=rd.B('wh2',p,6)+bytes([2,0])+struct.pack('>HH',battr,bt)
    return hdr,bytes(m)
def pals0(p):
    w,h,cells,_=decode0(p); return set(v[2] for v in cells.values() if v)

def blank(i):
    p=rd.L('wh2',0x295000+i)
    if rd.B('wh2',p+6)[0]!=0: return False
    w,h,c,_=decode0(p); return all(v is None for v in c.values())

if __name__=='__main__':
    b,c,ids,ext,s3=stage(int(sys.argv[1],16))
    print('blocs',[(hex(x),hex(y)) for x,y in b]); print('taille',sum(y-x for x,y in b))
    print('images',[hex(x) for x in ids]); print('ext',[hex(x) for x in ext])

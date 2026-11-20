"""Pièges des stages DM de WH2 : fermeture du code d'un gestionnaire de stage, blocs à recopier, images et boîtes."""
import re,sys,struct
sys.path.insert(0,'/home/claude/scripts')
import rd
from closure import load,one
get=load('wh2')
R0,R1=0x2a000,0x2c800
NOBR=('bset','bclr','btst','bchg')
# routines WH2 remplacées (pas de recopie) : cible -> nom de symbole de la banque
REPL={0x2c692:'trap_hit',0x2c71c:'trap_hit',0x2c724:'trap_rts',0x2c794:'trap_rts',0x2a05e:'trap_rts',0x2be3c:'trap_rts'}
def closure(entries):
    code={};ext=set();data=set();todo=list(entries);ids=set()
    while todo:
        a=todo.pop()
        while R0<=a<R1 and a not in code and a not in REPL:
            i=one(get,a); code[a]=i.size; m=i.mnemonic; op=i.op_str
            mm=re.match(r'#\$([0-9a-f]{3,4}), \$8\(a[0-6]\)',op)
            if mm and m.startswith(('move.w','cmpi.w')): ids.add(int(mm.group(1),16))
            for t in re.findall(r'#\$([0-9a-f]{5,6})\b',op):
                t=int(t,16)
                if R0<=t<R1 and re.search(r'\$4\(a[0-6]\)',op): todo.append(t)
            if 'pc' in op and m.startswith(('lea','move','pea')) and not m.startswith('movea.l') :
                data.add(int(re.search(r'\$([0-9a-f]+)\(pc',op).group(1),16))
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
    for d in data:
        base,fr,n=script(d); blocks.append((d,d+n)); ids|=set(fr)
    blocks.append((0x20b242,0x20b3a6))
    blocks=sorted(set(blocks))
    code=[tuple(r) for r in runs]+[(0x20b242,0x20b3a6)]
    return blocks,code,sorted(ids),ext
if __name__=='__main__':
    b,c,ids,ext=stage(int(sys.argv[1],16))
    print('blocs',[(hex(x),hex(y)) for x,y in b]); print('taille',sum(y-x for x,y in b))
    print('images',[hex(x) for x in ids]); print('ext',[hex(x) for x in ext])

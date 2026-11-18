import re,sys,pickle,os
sys.path.insert(0,'/home/claude/scripts')
from closure import load,one
def norm(i):
    op=i.op_str
    op=re.sub(r'\$0\((a\d)\)',r'(\1)',op)
    op=re.sub(r'\$[0-9a-f]{4,6}\.l','ADDR',op)
    if i.mnemonic.startswith(('b','db','jsr','jmp','lea','pea')) and not i.mnemonic.startswith(('btst','bset','bclr','bchg')):
        op=re.sub(r'\$[0-9a-f]+(\(pc\))?','TGT',op)
    op=re.sub(r'#\$[0-9a-f]{5,6}','#ADDR',op)
    m=i.mnemonic.replace('.s','.b')
    if m in('bsr.w','bsr.b'): m='bsr'
    if m.startswith('b') and m[-2:] in('.w','.b') and not m.startswith(('btst','bset','bclr','bchg')): m=m[:-2]
    if m=='jsr' or m=='bsr': m='CALL'
    if m in('jmp','bra'): m='JUMP'
    return m+' '+op
def seq(get,a,n):
    out=[];pos=a
    for _ in range(n):
        i=one(get,pos)
        if i is None: out.append('??'); break
        out.append(norm(i)); pos+=i.size
        if i.mnemonic in('rts','rte') or i.mnemonic.startswith(('jmp','bra')): break
    return out
def index(tag):
    p=f'/home/claude/work/{tag}_norm.pkl'
    if os.path.exists(p): return pickle.load(open(p,'rb'))
    get=load(tag); idx={}
    for base in (0x400,0x200000):
        end=0x100000 if base==0x400 else 0x300000
        for a in range(base,end,2):
            i=one(get,a)
            if i: idx.setdefault(norm(i),[]).append(a)
    pickle.dump(idx,open(p,'wb')); return idx
if __name__=='__main__':
    idx=index('whp'); g2=load('wh2'); gp=load('whp')
    for x in sys.argv[1:]:
        a=int(x,16); s=seq(g2,a,10)
        cands=[c for c in idx.get(s[0],[]) if seq(gp,c,len(s))==s]
        print(hex(a),len(s),'->',[hex(c) for c in cands[:6]] or '(aucun)')

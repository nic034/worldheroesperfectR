"""Correspondance des variables a6-relatives WH2 -> WHP par alignement de séquences d'instructions."""
import re,sys,pickle,os
from collections import defaultdict,Counter
from capstone import *
md=Cs(CS_ARCH_M68K,CS_MODE_M68K_000|CS_MODE_BIG_ENDIAN)
W=5
VR=re.compile(r'(-?\$[0-9a-f]+)\(a6\)')
def sweep(tag,ranges):
    lo=open(f'/home/claude/work/{tag}_lo.bin','rb').read(); hi=open(f'/home/claude/work/{tag}_hi.bin','rb').read()
    out=[]
    for a0,a1 in ranges:
        d=lo if a0<0x100000 else hi; base=0 if a0<0x100000 else 0x200000
        a=a0
        while a<a1:
            got=False
            for i in md.disasm(d[a-base:a-base+12],a,1):
                out.append((i.address,i.mnemonic,i.op_str)); a+=i.size; got=True
            if not got: out.append((a,'dc.w','')); a+=2
    return out
def norm(m,op):
    vars_=[int(x.replace('$',''),16) if not x.startswith('-') else -int(x[2:],16) for x in VR.findall(op)]
    o=VR.sub('V(a6)',op)
    if m.startswith(('b','db','jsr','jmp')) and not m.startswith(('btst','bset','bclr','bchg')): o=re.sub(r'\$[0-9a-f]+','T',o)
    o=re.sub(r'#\$[0-9a-f]{5,8}','#A',o)
    o=re.sub(r'\$[0-9a-f]{5,8}(\.l)?','A',o)
    return m+' '+o, vars_
def windows(ins):
    N=[norm(m,o) for _,m,o in ins]
    idx=defaultdict(list)
    for k in range(len(ins)-W):
        key=tuple(n for n,_ in N[k:k+W])
        if not any(v for _,v in N[k:k+W]): continue
        idx[key].append(k)
    return N,idx
R2=[(0x8000,0x60000),(0x200000,0x210000)]
RP=[(0x8000,0x60000)]
i2=sweep('wh2',R2); ip=sweep('whp',RP)
N2,x2=windows(i2); NP,xp=windows(ip)
votes=defaultdict(Counter)
for key,l2 in x2.items():
    lp=xp.get(key)
    if not lp or len(l2)>2 or len(lp)>2: continue
    for k2 in l2:
        for kp in lp:
            for j in range(W):
                v2=N2[k2+j][1]; vp=NP[kp+j][1]
                for a,b in zip(v2,vp): votes[a][b]+=1
res={a:c.most_common(3) for a,c in votes.items()}
pickle.dump(res,open('/home/claude/work/varmap.pkl','wb'))
print(len(res),'variables WH2 appariées')

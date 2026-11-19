import sys,re; sys.path.insert(0,'/home/claude/scripts')
from closure import load,walk,one
import rd
from collections import defaultdict
g=load('wh2')
def jumptables(ins):
    """movea.l $T(pc, d0.w), a0 ; jmp (a0) -> entrées de table"""
    out=[]
    for a,i in ins.items():
        if i and i.mnemonic.startswith('movea.l') and '(pc, d0.w)' in i.op_str:
            t=int(re.search(r'\$([0-9a-f]+)',i.op_str).group(1),16)
            k=0
            while True:
                v=rd.L('wh2',t+4*k)
                if not (0x400<=v<0x60000 or 0x200000<=v<0x300000): break
                out.append(v); k+=1
                if k>64: break
    return out
def closure(entries,lo,hi):
    todo=list(entries); seen=set(); allins={}; ext=set()
    while todo:
        e=todo.pop()
        if e in seen: continue
        seen.add(e)
        ins,calls,states=walk(g,e)
        for a,i in ins.items():
            if i: allins[a]=i
        for c in list(calls)+list(states)+jumptables(ins):
            if lo<=c<hi: todo.append(c)
            else: ext.add(c)
    return allins,ext
VR=re.compile(r'(-?\$[0-9a-f]+)\(a6\)')
def report(allins,ext):
    uses=defaultdict(set)
    for a,i in allins.items():
        for v in VR.findall(i.op_str):
            uses[v].add(i.mnemonic.split('.')[0])
    print('instr',len(allins),'plage %x-%x'%(min(allins),max(allins)))
    print('externes',' '.join(sorted(hex(x) for x in ext)))
    print('variables',' '.join('%s[%s]'%(v,','.join(sorted(s))) for v,s in sorted(uses.items())))
if __name__=='__main__':
    E=[int(x,16) for x in sys.argv[3:]]
    a,e=closure(E,int(sys.argv[1],16),int(sys.argv[2],16)); report(a,e)

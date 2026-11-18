import sys; sys.path.insert(0,'/home/claude/scripts')
from ms_closure import *
CUT={0x188c8}
def full(tag='wh2',entries=(0x4220c,0x42556,0x4255e,0x425a2,0x425e6),cut=CUT):
    get=load(tag)
    funcs={};todo=list(entries);bios=set()
    while todo:
        e=todo.pop()
        if e in funcs or e in cut: continue
        if e>=0xc00000: bios.add(e); continue
        s,c,st=walk(get,e)
        funcs[e]=s
        todo.extend(c|st)
    return funcs,bios
if __name__=='__main__':
    funcs,bios=full()
    lo=[f for f in funcs if f<0x100000]; hi=[f for f in funcs if f>=0x200000]
    print('funcs',len(funcs),'lo',len(lo),'hi',len(hi),'insns',sum(len(v) for v in funcs.values()))
    print('lo outside block:',sorted(hex(f) for f in lo if not 0x40000<=f<0x48000))
    print('hi:',sorted(hex(f) for f in hi))

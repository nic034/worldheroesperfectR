import sys; sys.path.insert(0,'/home/claude/scripts')
import closure
from closure import *
closure.INLINE.update({0x200942:30}); closure.INLINE_PTRS.update({0x200942:[8]})
def compute(tag,entries,rng=(0x40000,0x48000)):
    get=load(tag)
    funcs={};todo=list(entries);ext=set()
    while todo:
        e=todo.pop()
        if e in funcs: continue
        s,c,st=walk(get,e)
        funcs[e]=s
        for t in c|st:
            if rng[0]<=t<rng[1]: todo.append(t)
            else: ext.add(t)
    return funcs,ext
if __name__=='__main__':
    f,e=compute('wh2',[0x4220c,0x42556,0x4255e,0x425a2,0x425e6])
    print('internal',len(f),'insns',sum(len(v) for v in f.values()))
    print(sorted(hex(x) for x in f))
    print('external',len(e),sorted(hex(x) for x in e))

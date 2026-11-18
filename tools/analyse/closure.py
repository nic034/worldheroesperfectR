import re,sys,json
from capstone import *
md=Cs(CS_ARCH_M68K,CS_MODE_M68K_000|CS_MODE_BIG_ENDIAN)
def load(tag):
    lo=open(f'/home/claude/work/{tag}_lo.bin','rb').read(); hi=open(f'/home/claude/work/{tag}_hi.bin','rb').read()
    def get(a,n):
        if a<0x100000: return lo[a:a+n]
        if 0x200000<=a<0x300000: return hi[a-0x200000:a-0x200000+n]
        return b''
    return get
def one(get,a):
    b=get(a,12)
    for i in md.disasm(b,a,1): return i
    return None
INLINE={}
INLINE_PTRS={}
def walk(get,entry,stop_at=None):
    """flow-follow a function; return (insns dict, call targets, state targets)"""
    seen={};todo=[entry];calls=set();states=set()
    while todo:
        a=todo.pop()
        while a not in seen:
            i=one(get,a)
            if i is None: seen[a]=None; break
            seen[a]=i
            m=i.mnemonic; op=i.op_str
            tgt=None
            mm=re.match(r'^\$([0-9a-f]+)(\.l|\.w)?$',op.split(',')[0].strip()) if op else None
            if m in('jsr','bsr','bsr.w','bsr.b','bsr.s') :
                mt=re.search(r'\$([0-9a-f]+)',op)
                if mt and '(a' not in op:
                    t=int(mt.group(1),16); calls.add(t)
                    if t in INLINE:
                        n=INLINE[t]; raw=get(a+i.size,n)
                        for off in INLINE_PTRS.get(t,[]):
                            states.add(int.from_bytes(raw[off:off+4],'big'))
                        a+=i.size+n; continue
            if m.startswith('move.l') and re.search(r'#\$([0-9a-f]+), \$4\(a[0-6]\)',op):
                states.add(int(re.search(r'#\$([0-9a-f]+)',op).group(1),16))
            if m.startswith('b') and m not in ('bsr','bsr.w','bsr.b','bset.b','bclr.b','btst.b','bchg.b','bset','bclr','btst','bchg') and not m.startswith('bsr'):
                mt=re.search(r'\$([0-9a-f]+)',op)
                if mt: todo.append(int(mt.group(1),16))
                if m.startswith('bra'): break
            if m.startswith('db'):
                mt=re.search(r'\$([0-9a-f]+)$',op); 
                if mt: todo.append(int(mt.group(1),16))
            if m in ('jmp',):
                mt=re.search(r'^\$([0-9a-f]+)',op)
                if mt and '(' not in op: calls.add(int(mt.group(1),16))
                break
            if m in ('rts','rte'): break
            a+=i.size
    return seen,calls,states

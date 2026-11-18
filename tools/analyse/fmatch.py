import re,sys
sys.path.insert(0,'/home/claude/scripts')
from closure import load,one
W=open('/home/claude/work/whp_lo.bin','rb').read()+open('/home/claude/work/whp_hi.bin','rb').read()
def addr(o): return o if o<0x100000 else o+0x100000
def pattern(tag,a,n=32):
    get=load(tag); out=b''; pos=a; total=0
    while total<n:
        i=one(get,pos)
        if i is None: break
        b=bytes(get(pos,i.size)); 
        rx=re.escape(b)
        # wildcard absolute longs and 16-bit pc-relative displacements
        if re.search(r'\$[0-9a-f]{5,6}(\.l)?\b',i.op_str) or 'pc' in i.op_str or i.mnemonic.startswith(('b','db')) and not i.mnemonic.startswith(('btst','bset','bclr','bchg')):
            rx=re.escape(b[:2])+b'.'*(len(b)-2)
        out+=rx; total+=i.size; pos+=i.size
        if i.mnemonic in ('rts','rte','jmp'): break
    return out
def match(tag,a,n=32):
    p=pattern(tag,a,n)
    return [addr(m.start()) for m in re.finditer(p,W,re.S) if m.start()%2==0]
if __name__=='__main__':
    for x in sys.argv[1:]:
        a=int(x,16); r=match('wh2',a)
        print(hex(a),'->',[hex(v) for v in r[:5]], '' if r else '(aucun)')

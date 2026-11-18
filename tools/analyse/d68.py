import sys
from capstone import *
md=Cs(CS_ARCH_M68K,CS_MODE_M68K_000|CS_MODE_BIG_ENDIAN)
md.detail=False
def dis(tag,start,end):
    lo=open(f'/home/claude/work/{tag}_lo.bin','rb').read()
    hi=open(f'/home/claude/work/{tag}_hi.bin','rb').read()
    def get(a,n):
        if a<0x100000: return lo[a:a+n]
        if 0x200000<=a<0x300000: return hi[a-0x200000:a-0x200000+n]
    a=start
    out=[]
    while a<end:
        b=get(a,12)
        ok=False
        for i in md.disasm(b,a,1):
            out.append(f'{i.address:06x}: {b[:i.size].hex():<16} {i.mnemonic} {i.op_str}'); a+=i.size; ok=True
        if not ok:
            out.append(f'{a:06x}: {b[:2].hex():<16} dc.w ${b[:2].hex()}'); a+=2
    return out
if __name__=='__main__':
    tag=sys.argv[1]; s=int(sys.argv[2],16); e=int(sys.argv[3],16)
    print('\n'.join(dis(tag,s,e)))

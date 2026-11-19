import sys
from capstone import *
md=Cs(CS_ARCH_M68K,CS_MODE_M68K_000|CS_MODE_BIG_ENDIAN)
lo=open('/home/claude/work/wh2_lo.bin','rb').read(); hi=open('/home/claude/work/wh2_hi.bin','rb').read()
key=sys.argv[1] if len(sys.argv)>1 else '$4131'
res=[]
for base,d in ((0,lo),(0x200000,hi)):
    w=bytes.fromhex(key[1:].rjust(4,'0'))
    i=0
    while True:
        i=d.find(w,i)
        if i<0: break
        if i%2==0:
            for back in (2,4):
                s=i-back
                if s<0: continue
                ins=list(md.disasm(d[s:s+10],base+s,1))
                if ins and ins[0].size>back and key in ins[0].op_str and '(a6)' in ins[0].op_str:
                    res.append((base+s,ins[0].mnemonic,ins[0].op_str)); break
        i+=1
for a,m,o in res: print(f'{a:06x} {m} {o}')
print(len(res),file=sys.stderr)

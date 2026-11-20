import sys,re,json
sys.path.insert(0,'/home/claude/scripts')
from closure import load,one
get=load('wh2')
R0,R1=0x2a000,0x2c800
entries=[0x2acec,0x2ab90,0x2aafc,0x2adf6,0x2af2c,0x2a7aa,0x2ad6e]
code={};ext=set();data=set();todo=list(entries)
NOBR=('bset','bclr','btst','bchg')
while todo:
    a=todo.pop()
    while R0<=a<R1 and a not in code:
        i=one(get,a)
        if i is None: break
        code[a]=i.size; m=i.mnemonic; op=i.op_str
        for t in re.findall(r'#\$([0-9a-f]{5,6})\b',op):
            t=int(t,16)
            if R0<=t<R1 and re.search(r'\$4\(a[0-6]\)',op): todo.append(t)
        for t in re.findall(r'#\$([0-9a-f]{5,6})\b',op):
            t=int(t,16)
            if not(R0<=t<R1) and 0x10000<=t<0x300000 and m.startswith(('move.l','lea')): ext.add(t)
        if 'pc' in op and m.startswith(('lea','move','pea')):
            t=int(re.search(r'\$([0-9a-f]+)\(pc',op).group(1),16); data.add(t)
        if m.startswith(('jsr','jmp','bsr')) or (m.startswith('b') and not m.startswith(NOBR)) or m.startswith('db'):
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
    elif a!=p: runs.append((s,p)); s=a
    p=a+code[a]
runs.append((s,p))
print('code runs',len(runs),'bytes',sum(e-s for s,e in runs))
print(' '.join(f'{s:x}-{e:x}' for s,e in runs))
print('ext',' '.join(hex(x) for x in sorted(ext)))
print('data',' '.join(hex(x) for x in sorted(data)))
json.dump(dict(runs=runs,ext=sorted(ext),data=sorted(data)),open('/home/claude/work/trapclos.json','w'))

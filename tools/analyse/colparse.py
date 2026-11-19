import sys; sys.path.insert(0,'/home/claude/scripts')
import rd
K={0x00:2,0x40:2,0x80:1,0xc0:3}
def parse(tag,a,ntiles=32):
    """segments d'une colonne : renvoie (fin, [(adresse d'un octet palette)], tuiles)"""
    pals=[]; t=0; p=a
    while t<ntiles:
        h0=rd.B(tag,p)[0]; c=h0&0x3f; ty=h0&0xc0
        pals.append(p+1)
        if c==0: p+=5; t+=1; continue
        if ty==0 and (rd.B(tag,p+2)[0]&0xc)==0xc: k=0
        else: k=K[ty]
        if ty==0x40: pals+= [p+5+2*i for i in range(c)]
        if ty==0xc0: pals+= [p+5+3*i for i in range(c)]
        p+=5+k*c; t+=c+1
    return p,pals,t
if __name__=='__main__':
    for x in sys.argv[1:]:
        e,r,t=parse('wh2',int(x,16)); print(x,'fin',hex(e),'tuiles',t,'palettes',sorted(set(hex(rd.B('wh2',q)[0]) for q in r)))

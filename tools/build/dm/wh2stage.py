"""Extraction d'un stage DM de WH2 : couche en colonnes, panorama, palettes."""
import sys; sys.path.insert(0,'/home/claude/scripts')
import rd
K={0x00:2,0x40:2,0x80:1,0xc0:3}
def stream(p,ntiles=64):
    """segments d'un flux de colonnes ; renvoie (fin, adresses des octets palette)"""
    pals=[]; attrs=[]; t=0
    while t<ntiles:
        h0=rd.B('wh2',p)[0]; c=h0&0x3f; ty=h0&0xc0
        pals.append(p+1); attrs.append(p+2)
        if c==0: p+=5; t+=1; continue
        k=0 if (ty==0 and (rd.B('wh2',p+2)[0]&0xc)==0xc) else K[ty]
        if ty==0x40: pals+=[p+5+2*i for i in range(c)]
        if ty==0xc0: pals+=[p+5+3*i for i in range(c)]; attrs+=[p+5+3*i+1 for i in range(c)]
        if ty==0x00 and k==2: attrs+=[p+5+2*i for i in range(c)]
        p+=5+k*c; t+=c+1
    assert t==ntiles,(hex(p),t)
    stream.attrs=attrs
    return p,pals
def layer(S):
    st=rd.L('wh2',0xfecc+S*16)
    ptr=[rd.L('wh2',st+4*i) for i in range(5)]; spr=rd.W('wh2',st+20)
    tab=ptr[4]; seqs=ptr[:4]
    # pointeurs de flux : longs pairs à partir de la table, tant qu'ils pointent après la table
    streams=set(); a=tab
    lo_=min(seqs+[tab])
    while True:
        v=rd.L('wh2',a)
        if a>=min(streams|{1<<30}): break
        if lo_<v<0x300000 and v>tab: streams.add(v)
        a+=2
    streams=sorted(streams)
    pals=[]; attrs=[]; end=streams[0]
    for s in streams:
        e,pl=stream(s); pals+=pl; attrs+=stream.attrs; end=max(end,e)
    for s,n in zip(streams,streams[1:]+[end]):
        e,_=stream(s); assert e==n or s==streams[-1], ('trou',hex(s),hex(e),hex(n))
    return dict(struct=st,ptr=ptr,spr=spr,start=lo_,end=end,streams=streams,pals=pals,attrs=attrs)
def pano(S):
    pb,pa=rd.L('wh2',0x102cc+S*8),rd.L('wh2',0x102cc+S*8+4)
    pals=[]
    for base,n in ((pb,0x780),(pa,0x640)):
        for o in range(0,n,4):
            if rd.W('wh2',base+o): pals.append(base+o+2)
    return dict(B=pb,A=pa,pals=pals)
def palsrc(S):
    """palettes WH2 du stage : dest -> src (liste 0x9000)"""
    p=rd.L('wh2',0x9000+S*4); m={}
    while True:
        d0,d1,d2=rd.W('wh2',p),rd.W('wh2',p+2),rd.W('wh2',p+4); p+=6
        if d2==0: break
        for i in range(d2): m[d0+i]=d1+i
    return m
if __name__=='__main__':
    for S in (0x12,0x13,0x15,0x16,0x17,0x19,0x1a,0x1c):
        L_=layer(S); P=pano(S)
        used=set(rd.B('wh2',a)[0] for a in L_['pals'])|set(rd.B('wh2',a)[0] for a in P['pals'])
        print('%02x couche %06x-%06x (%d o) %d flux, spr %d | panorama %06x %06x | %d palettes %s'%(S,L_['start'],L_['end'],L_['end']-L_['start'],len(L_['streams']),L_['spr'],P['B'],P['A'],len(used),' '.join('%x'%u for u in sorted(used))))

import zipfile,sys,os
from pathlib import Path

root = Path(__file__).resolve().parents[2]
W = os.environ.get('WHPR_WORK_DIR', str(root / 'work'))
def zset(path,entries):
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for name,data in entries: z.writestr(name,data)
def rd(p,n=None):
    d=open(p,'rb').read(); return d if n is None else d[:n]
out=sys.argv[1] if len(sys.argv)>1 else W
p1=sys.argv[2] if len(sys.argv)>2 else f'{W}/whp/090-p1.rom'
os.makedirs(out, exist_ok=True)
# Les pilotes MVS et AES de MAME ont chacun leur propre set BIOS.
common_bios = [
    ('000-lo.lo', rd(f'{W}/neogeo/ng-lo.rom')),
    ('uni-bios_4_0.rom', rd(f'{W}/neogeo/uni-bios.rom')),
]
zset(f'{out}/neogeo.zip', common_bios + [
    ('sp-s2.sp1', rd(f'{W}/neogeo/neo-geo.rom')),
    ('sfix.sfix', rd(f'{W}/neogeo/sfix.sfix')),
    ('sm1.sm1', rd(f'{W}/neogeo/ng-sm1.rom')),
])
aes_bios = Path(out) / 'aes.zip'
if not aes_bios.exists():
    zset(aes_bios, common_bios)
w=f'{W}/whp/'
c1=rd(w+'090-c1.rom'); c2=rd(w+'090-c2.rom'); H=0x200000
c1=c1[H:]+c1[:H]; c2=c2[H:]+c2[:H]
e=[('090-p1.p1',rd(p1)),('090-s1.s1',rd(w+'090-s1.rom')),('090-m1.m1',rd(w+'090-m1.rom')),
   ('090-v1.v1',rd(w+'090-v1.rom')),('064-v2.v2',rd(w+'090-v2.rom')),('090-v3.v3',rd(w+'090-v3.rom')),
   ('090-c1.c1',c1),('090-c2.c2',c2)]
for i in range(3,7): e.append((f'064-c{i}.c{i}',rd(w+f'090-c{i}.rom',0x200000)))
e.append(('064-c7.c7',rd(w+'090-c7.rom'))); e.append(('064-c8.c8',rd(w+'090-c8.rom')))
zset(f'{out}/whp.zip',e)
w=f'{W}/wh2/'
e=[(f'057-c{i}.c{i}',rd(w+f'057-c{i}.rom')) for i in range(1,7)]+[('057-p1.p1',rd(w+'057-p1.rom')),('057-s1.s1',rd(w+'057-s1.rom')),('057-m1.m1',rd(w+'057-m1.rom')),('057-v1.v1',rd(w+'057-v1.rom')),('057-v2.v2',rd(w+'057-v2.rom'))]
zset(f'{out}/wh2.zip',e)
print('sets written to',out)

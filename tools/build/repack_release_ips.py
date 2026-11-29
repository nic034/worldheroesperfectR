#!/usr/bin/env python3
"""Repackage the exact published WHPR IPS archive; no ROM inputs needed."""
import hashlib,io,json,sys,zipfile
from pathlib import Path
sha=lambda b:hashlib.sha256(b).hexdigest()
old='373c9566272a2957ae13693fd3ea3290ff608e0c487354943dee01f1a72180ca'
new='b44c701438879ab8a648771cff6dfb2478042d569aa2f3403c5e005820a8b2f9'
neo='b13404f33d57010e0d5f7d99f53cfa37c36cc6ca87c6451ba76bd007968162d9'
path=Path(sys.argv[1]);xml=Path(sys.argv[2]).read_bytes();original=path.read_bytes()
if sha(original)==new:
    Path(sys.argv[3]).write_bytes(original)
    sys.exit(0)
assert sha(original)==old
with zipfile.ZipFile(io.BytesIO(original)) as z:
    bd=z.read('base.zip');fd=z.read('final.zip');meta=json.loads(z.read('release.json'))
assert sha(bd)==meta['base_sha256'] and sha(fd)==meta['final_sha256']
with zipfile.ZipFile(io.BytesIO(fd)) as z: files={n:z.read(n) for n in z.namelist()}
m=json.loads(files['manifeste.json']);e=next(e for e in m if e['cible']=='whpr-p1.p1');assert e['cible_crc32']=='c238e2cf'
patch=b'PATCH'+b''.join(o.to_bytes(3,'big')+b'\0\1'+bytes([v]) for o,v in [(534806,9),(876124,26)])+b'EOF'
files[e['ips']]=patch;e['ips_taille']=len(patch);e['cible_crc32']='1c179c73';e['cible_sha1']='0c60aa6a477567903a8ee5aaac3483377d5791f5'
files['manifeste.json']=(json.dumps(m)+'\n').encode()
assert files['neogeo.xml'].replace(b'c238e2cf',b'1c179c73').replace(b'f6fc2dd9e98cafe3759770242c53351464aa9eed',b'0c60aa6a477567903a8ee5aaac3483377d5791f5')==xml
files['neogeo.xml']=xml
def pack(files):
    mem=io.BytesIO()
    with zipfile.ZipFile(mem,'w',zipfile.ZIP_DEFLATED) as z:
        for n,b in files.items():
            zi=zipfile.ZipInfo(n,(2026,11,29,21,2,30));zi.compress_type=zipfile.ZIP_DEFLATED;z.writestr(zi,b)
    return mem.getvalue()
fd2=pack(files);meta.update(final_sha256=sha(fd2),neo_sha256=neo)
res=pack({'base.zip':bd,'final.zip':fd2,'release.json':(json.dumps(meta)+'\n').encode()})
print(sha(fd2),sha(res));assert sha(res)==new
Path(sys.argv[3]).write_bytes(res)

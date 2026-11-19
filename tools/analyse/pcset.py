import sys
s=set()
for line in open(sys.argv[1],errors='replace'):
    c=line.find(':')
    if c==6:
        try: s.add(int(line[:6],16))
        except: pass
open(sys.argv[2],'w').write('\n'.join('%06x'%a for a in sorted(s)))
print(len(s))

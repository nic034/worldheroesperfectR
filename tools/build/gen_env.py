import os
import struct
from pathlib import Path

from vram import load_replay

work = Path(os.environ['WHPR_WORK_DIR'])
ram=bytearray((work / 'wh2_ms_ram.bin').read_bytes())
MAP=[(0x40000,0x50000,0x200000),(0x8000,0x20000,0x248000)]
def reloc(v):
    for a,b,d in MAP:
        if a<=v<b: return v+d
# relocate object routine pointers (+4) for active slots
routines=set()
for s in range(0,0x3100,0x80):
    if ram[s+0x28]:
        v=struct.unpack('>I',ram[s+4:s+8])[0]
        if reloc(v): routines.add(v); ram[s+4:s+8]=struct.pack('>I',reloc(v))
open('env_routines.txt','w').write(' '.join(hex(r) for r in sorted(routines)))
# ranges saved (WHP) + loaded (WH2)
SAVE=[(0x108200,0x100),(0x108ee0,2),(0x109000,0x100),(0x10b000,0x10),(0x10b030,0x10),(0x10b0d0,0x10),(0x10b400,0x10),
      (0x10c000,0x10),(0x10c130,0x20),(0x10c220,0x10),(0x10c500,0x80),(0x10c800,0x20),(0x10e200,0x10),(0x10602e,2),(0x10e900,4)]
assert sum(n for a,n in SAVE)<0x800
out=['env_ranges:']                      # dans la section .e d'enter.s (seule section extraite par objcopy)
for a,n in SAVE: out.append(f'        .long 0x{a:x}\n        .word {n//2-1}')
out.append('        .long 0')
out.append('env_slots:')
out.append('        .incbin "env_slots.bin"')
out.append('env_data:')
out.append('        .incbin "env_data.bin"')
open('env_slots.bin','wb').write(bytes(ram[0:0x3100]))
open('env_data.bin','wb').write(b''.join(bytes(ram[a-0x100000:a-0x100000+n]) for a,n in SAVE))
open('env_tables.s','w').write('\n'.join(out)+'\n')
Path('env_vram.bin').write_bytes(load_replay(work))
print('routines',sorted(hex(r) for r in routines))

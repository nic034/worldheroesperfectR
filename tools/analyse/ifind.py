"""Recherche d'instructions par texte désassemblé (sous-chaîne) : ifind.py tag 'motif' ['motif2'...]"""
import sys
from capstone import *
md=Cs(CS_ARCH_M68K,CS_MODE_M68K_000|CS_MODE_BIG_ENDIAN)
tag=sys.argv[1]
lo=open(f'/home/claude/work/{tag}_lo.bin','rb').read()
for a in range(0x400,0x100000,2):
    for i in md.disasm(lo[a:a+10],a,1):
        t=f'{i.mnemonic} {i.op_str}'
        for p in sys.argv[2:]:
            if p in t: print('%06x %s'%(a,t))

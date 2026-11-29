"""Guard fix for the final hit of Son Gokuu's normal throw. Applies to P1 CPU-order low image."""
OLD = bytes.fromhex('4a036700fb360c0300016700fb2e4e753015b06e4102670c3010b06e4102670470004e754a036700fb120c0300026700fb0a4e75')
NEW = bytes.fromhex('4a0367040c0300014e750c41009a671a6008b3fc00240a5c67f0302e4102b0556708b050670470004e754a0367040c0300024e75')
PATCHES = ((0x4bfe0, bytes.fromhex('4eba00a0'), bytes.fromhex('4eba00a2')), (0x4c072, OLD, NEW))
def apply(lo):
    for a,old,new in PATCHES:
        if len(old)!=len(new) or lo[a:a+len(old)]!=old:
            raise ValueError(f'Unexpected WHP opcode at {a:06x}')
    for a,old,new in PATCHES:
        lo[a:a+len(new)]=new

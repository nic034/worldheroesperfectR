"""Length-neutral victory-dialogue margin fix (no executable-code changes)."""
BANK=0x100000
BOX=0x2e80c
STRIDE=47
RIGHT=44
ROWS=8
COMBAT_BANKS=(1,3,4,5,6,7)


def require(ok,message):
    if not ok:
        raise ValueError(message)


def quote_bank(bank):
    """Use the existing opaque interior tile on the outside-right margin.

    This function accepts only the native bank-local row layout. It leaves
    the 36 frame tiles, all positions, terminators, and graphics files alone.
    """
    require(len(bank)==BANK,'Unexpected quote bank length')
    out=bytearray(bank)
    for row in range(ROWS):
        i=BOX+row*STRIDE
        edge=0x0d if row==0 else 0x2d if row==ROWS-1 else 0x1d
        require(out[i:i+8]==bytes((0x70,0x15+row,0xfc,9,0x20,0x20,0xfc,0xb4)), 'Quote row moved')
        require(out[i+8:i+RIGHT]==bytes([edge])+bytes([edge+1])*34+bytes([edge+2]),'Quote frame changed')
        require(out[i+RIGHT:i+STRIDE]==b'\x20\x20\xfe','Unexpected quote margin')
        out[i+RIGHT:i+RIGHT+2]=b'\x1e\x1e'
    return bytes(out)


def quote_program(program):
    require(len(program)==8*BANK,'Unexpected program size')
    out=bytearray(program)
    for b in COMBAT_BANKS:
        out[b*BANK:(b+1)*BANK]=quote_bank(program[b*BANK:(b+1)*BANK])
    return bytes(out)

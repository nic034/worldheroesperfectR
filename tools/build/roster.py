"""19-character selection candidate. Native portraits and navigation, plus Zeus miniature.
CPU-order P1 low and high (bank zero). New image id DB34 uses an originally empty entry.
Default portrait derived from the stock Zeus selection frame.
"""
import struct,zipfile
from pathlib import Path

FIGHTERS = 19
STATES_PER_FIGHTER = 0x180
CLASS_TABLE = 0x59C84
SCRIPT_TABLE_POINTER = 0x5D500
SCRIPT_TABLE = 0x5D52C
CLASS_READERS = (0x153BA, 0x1548E)
SCRIPT_READERS = (0x153DA, 0x154AE, 0x160A6, 0x1614E, 0x16202, 0x16310)
FIXED_P1_LIMIT = 0x100000
NATIVE_STATES = FIGHTERS * STATES_PER_FIGHTER
SELECTOR_DESCRIPTOR = 0x1E452
SELECTOR_DIRECTIONS = (0x1E462, 0x1E476, 0x1E48A, 0x1E49E)
SELECTOR_POSITIONS = 0x1E4B2
SELECTOR_SLOTS = FIGHTERS + 1  # Includes the reserved ID zero.
SELECTOR_RESERVATION_SIZE = 16 + 4 * (SELECTOR_SLOTS + 1) + 4 * (SELECTOR_SLOTS + 1) + 12


def _read_exact(program, address, length, label):
    if address < 0 or length < 0 or address + length > len(program):
        raise ValueError(f'incomplete {label} at {address:#x}')
    return program[address:address + length]


def patch(buf,a,old,new):
    if type(a) is not int or len(old) != len(new):
        raise ValueError('invalid roster patch range or length')
    if _read_exact(buf, a, len(old), 'roster patch') != old:
        raise ValueError(f'unexpected roster bytes at {a:#x}')
    buf[a:a+len(old)]=new

# Direction table byte offsets (UP, DOWN, LEFT, RIGHT).
HANZOU = 2
ZEUS = 17
ZEUS_NAVIGATION = (
    (SELECTOR_DIRECTIONS[1] + HANZOU, 1, ZEUS),
    (SELECTOR_DIRECTIONS[0] + ZEUS, 7, HANZOU),
)


def apply_zeus_navigation(program):
    """Make Down from Hanzou reach Zeus and Up return to Hanzou.

    Input is the already-enabled 19-fighter selector, with its original
    Zeus route from ID 7 still intact. No other direction is modified.
    Validate both sites before writing either one.
    """
    for address, old, _ in ZEUS_NAVIGATION:
        if _read_exact(program, address, 1, 'Zeus navigation') != bytes([old]):
            raise ValueError(f'unexpected Zeus navigation byte at {address:#x}')
    for address, old, new in ZEUS_NAVIGATION:
        patch(program, address, bytes([old]), bytes([new]))


def apply_roster(lo,hi):
    hi=bytearray(hi)
    for a,old in zip((0x1e322,0x1e326,0x1e32a),(0x1e332,0x1e392,0x1e3f2)):
        patch(lo,a,struct.pack('>I',old),struct.pack('>I',0x1e452))
    for a,old in ((0x1dd20,'6700f94a'),(0x1dd2c,'6700f93e')):
        patch(lo,a,bytes.fromhex(old),bytes.fromhex('4e714e71'))
    # 17 = Zeus. Keep the route from ID 7 and center the new third-row cell.
    for a,old,new in ((0x1e476+7,5,17),(0x1e462+17,0,7),(0x1e476+17,0,5),(0x1e48a+17,0,2),(0x1e49e+17,0,3)):
        patch(lo,a,bytes([old]),bytes([new]))
    apply_zeus_navigation(lo)
    patch(lo,0x1e4b2+17*4,bytes(4),bytes.fromhex('70009200'))
    # Reuse stock no-op portrait object for Zeus. New image descriptor in bank 0 padding.
    # Shift the portrait and cursor left by six position units (12 display pixels).
    patch(lo,0x1dca0+6,bytes.fromhex('9000'),bytes.fromhex('8a00'))
    patch(lo,0x1dca0+10,bytes.fromhex('000c'),bytes.fromhex('db34'))
    patch(hi,0x62800+0xdb34,bytes.fromhex('00272800'),bytes.fromhex('002627b0'))
    patch(hi,0x627b0,bytes(16),bytes.fromhex('040000000101030034108230002e9a9e'))
    return bytes(hi)


def relocate_selector_tables(program, address):
    """Prepare a 20th slot in a caller-reserved fixed-P1 region.

    The new row is unreachable and has no portrait or game data. Callers must
    verify that the allocation is unused, independently of its zero padding.
    This preparation is not part of the production roster build.
    """
    descriptor, directions, positions = SELECTOR_DESCRIPTOR, SELECTOR_DIRECTIONS, SELECTOR_POSITIONS
    slots, size = SELECTOR_SLOTS, SELECTOR_RESERVATION_SIZE
    if (type(address) is not int or address < 0x20000 or address % 2
            or address + size > min(len(program), FIXED_P1_LIMIT)):
        raise ValueError('selector reservation must be word-aligned in fixed P1')
    # Protect the known contiguous span of native classes, intervening data
    # (including the damage-resistance table), and script pointers, even if a
    # malformed input happens to contain zeros there. This is not an allocator:
    # the caller must still independently establish that other space is unused.
    if address < SCRIPT_TABLE + NATIVE_STATES * 4 and address + size > CLASS_TABLE:
        raise ValueError('selector reservation overlaps native fighter data')
    if _read_exact(program, address, size, 'selector reservation') != bytes(size):
        raise ValueError('selector reservation is not zero-filled')
    layout = bytearray()
    if struct.unpack('>4I', _read_exact(program, descriptor, 16, 'selector direction descriptor')) != directions:
        raise ValueError('unexpected selector direction descriptor')
    for i in range(len(directions)):
        layout.extend(struct.pack('>I', address + 16 + i * (slots + 1)))
    for direction in directions:
        entries = _read_exact(program, direction, slots, 'selector direction table')
        if any(index >= slots for index in entries):
            raise ValueError('selector direction table contains an invalid fighter ID')
        layout.extend(entries)
        layout.append(0)
    relocated_positions = address + len(layout)
    layout.extend(_read_exact(program, positions, slots * 4, 'selector positions'))
    layout.extend(bytes(4))
    helper = address + len(layout)
    # Original D1 scaling stays at $1E314. Load the relocated position and
    # return to the original caller from the out-of-line helper.
    layout.extend(bytes.fromhex('41f9') + struct.pack('>I', relocated_positions))
    layout.extend(bytes.fromhex('2ab010004e75'))
    if len(layout) != size:
        raise ValueError('unexpected selector reservation size')
    result = bytearray(program)
    patch(result, address, bytes(len(layout)), layout)
    for pointer in range(0x1e322, 0x1e332, 4):
        patch(result, pointer, struct.pack('>I', descriptor), struct.pack('>I', address))
    patch(result, 0x1e318, bytes.fromhex('41fa01982ab010004e75'),
          bytes.fromhex('4ef9') + struct.pack('>I', helper) + bytes.fromhex('4e714e71'))
    return bytes(result)


def audit_fighter_state_tables(program):
    """Validate the native readers before preparing an extended roster."""
    for sites, opcode, table in (
        (CLASS_READERS, b'\x43\xf9', CLASS_TABLE),
        (SCRIPT_READERS, b'\x20\x79', SCRIPT_TABLE_POINTER),
    ):
        instruction = opcode + struct.pack('>I', table)
        for site in sites:
            if _read_exact(program, site, len(instruction), 'fighter state table reader') != instruction:
                raise ValueError(f'unexpected fighter state table reader at {site:#x}')
    script_table, = struct.unpack('>I', _read_exact(program, SCRIPT_TABLE_POINTER, 4, 'fighter script-table pointer'))
    if script_table != SCRIPT_TABLE:
        raise ValueError('unexpected fighter script-table address')
    slots = NATIVE_STATES
    classes = _read_exact(program, CLASS_TABLE, slots, 'native fighter class table')
    if any(value >= 64 for value in classes):
        raise ValueError('invalid native fighter class table')
    fixed, banked = 0, 0
    scripts = _read_exact(program, script_table, slots * 4, 'native fighter script table')
    for pointer, in struct.iter_unpack('>I', scripts):
        if pointer == 0 or pointer & 1:
            raise ValueError(f'invalid native fighter script pointer {pointer:#x}')
        if pointer < FIXED_P1_LIMIT:
            fixed += 1
        elif 0x200000 <= pointer < 0x300000:
            banked += 1
        else:
            raise ValueError(f'native fighter script pointer outside ROM at {pointer:#x}')
    if fixed + banked != slots:
        raise ValueError('incomplete native fighter script table')
    return fixed, banked

# Column-major native Zeus idle selection sprite, observed in MAME (palette 34, no flips).
# Coordinates below are relative to the 112x144 frame; source uses hardware color indices.
HEAD_TILES={(2,0):0x26b1c,(1,1):0x36f2f,(2,1):0x36f33,(3,0):0x36f37,(3,1):0x36f38,(4,1):0x36f3c,(1,2):0x36f30,(2,2):0x36f34,(3,2):0x36f39,(4,2):0x36f3d,(5,2):0x36f3f}

def stock_face(stock_zip):
    from PIL import Image
    from tiles import decode_tile
    c=bytearray(0x2000000)
    with zipfile.ZipFile(stock_zip) as z:
        for i,off in zip(range(1,9,2),(0,0x800000,0x1000000,0x1800000)):
            a=next(x for x in z.namelist() if x.endswith(f'c{i}'));b=next(x for x in z.namelist() if x.endswith(f'c{i+1}'))
            A=z.read(a);B=z.read(b);assert len(A)==len(B)
            c[off:off+2*len(A):2]=A;c[off+1:off+2*len(B):2]=B
    # Keep transparency until compositing the face on a dark native palette background.
    frame=Image.new('L',(112,144))
    for (col,row),tile in HEAD_TILES.items():
        px=decode_tile(c,tile);frame.paste(Image.frombytes('L',(16,16),bytes(v for line in px for v in line)),(col*16,row*16))
    return frame.crop((37,11,69,51)).resize((22,30),Image.Resampling.NEAREST)


def portrait_bytes(stock_zip, face_path=None):
    from PIL import Image
    from logo_inputs import perm
    from tiles import decode_tile, encode_tile
    if face_path:
        with Image.open(face_path) as source:
            if source.format != 'PNG' or source.mode not in ('L', 'P') or source.size != (22, 30) or source.getextrema()[1] > 15:
                raise ValueError('Zeus portrait requires a 22 × 30 indexed PNG with color indices 0–15')
            face = Image.frombytes('L', source.size, source.tobytes())
    else:
        face = stock_face(stock_zip)
    thumb=Image.new('L',(32,32));thumb.paste(perm(1),(8,0,32,32));thumb.paste(perm(9),(9,1,31,31))
    for y in range(30):
        for x in range(22):
            v=face.getpixel((x,y))
            if v:thumb.putpixel((x+9,y+1),v)
    raw=bytearray(4*128)
    for col in range(2):
        for row in range(2):
            px=[[thumb.getpixel((col*16+x,row*16+y)) for x in range(16)]for y in range(16)]
            encode_tile(raw,col*2+row,px);assert decode_tile(raw,col*2+row)==px
    return bytes(raw[::2]),bytes(raw[1::2])

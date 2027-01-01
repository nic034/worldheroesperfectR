"""Bounded Death Match CPU recovery; guarded fixed/banked program windows."""
SIZES = (0x800000,)
CPU_ORIGIN = 0x2f390
CPU_LIMIT = 0x2f3e0
CPU_HOOK = 0xf9b7e
CPU_OLD = bytes.fromhex('032e340866406000fd56')
CPU_NEW = bytes.fromhex('4ef90002f3904e714e71')
# Reviewed Motorola encodings; independently check GNU assembly from
# src/asm/dm_cpu_recovery.s during the source build.
CPU_PAYLOAD = bytes.fromhex(
    '032e340867064ef9002f9bc40c2e0005df0a6536102e02070240003f'
    '662c7000102e62166602700145f900c042007200122e30d712321000'
    '123210000241000fb00165064ef9002f9bf44ef9002f98dc'
)
DM_BANKS = range(3,8)  # physical compact P-region bank indices (selectors 2..6)
ANCHORS = {0xf98dc: bytes.fromhex('588f4e75'),
           0xf9bc4: bytes.fromhex('102e3401'),
           0xf9bf4: bytes.fromhex('70001028')}

def require(ok, text):
    if not ok:
        raise ValueError(text)

def wordswap(data):
    require(len(data)%2==0,'Odd CPU byte count')
    result=bytearray(len(data))
    result[::2],result[1::2]=data[1::2],data[::2]
    return bytes(result)

def install_cpu_recovery_fixed(fixed, assembled=None):
    """Fixed CPU-endian P1 window; refuse occupied Turbo tail."""
    require(len(fixed)==0x100000,'Expected fixed 1 MiB CPU window')
    require(len(CPU_PAYLOAD)==CPU_LIMIT-CPU_ORIGIN,'Helper exceeds its reservation')
    require(assembled is None or assembled==CPU_PAYLOAD,'Source encoding differs from reviewed helper')
    require(fixed[CPU_ORIGIN:CPU_LIMIT]==bytes(CPU_LIMIT-CPU_ORIGIN),'CPU reservation occupied')
    updated=bytearray(fixed)
    updated[CPU_ORIGIN:CPU_LIMIT]=CPU_PAYLOAD
    return bytes(updated)

def cpu_program(program, assembled=None):
    require(len(program)==SIZES[0],'Unexpected compact P region')
    updated=bytearray(program)
    updated[:0x100000]=install_cpu_recovery_fixed(program[:0x100000],assembled)
    for i in DM_BANKS:
        base=i*0x100000
        for off,old in ANCHORS.items():
            require(program[base+off:base+off+len(old)]==old,'Recovery continuation moved')
        off=base+CPU_HOOK
        require(program[off:off+len(CPU_OLD)]==CPU_OLD,'Recovery dispatcher changed')
        updated[off:off+len(CPU_NEW)]=CPU_NEW
    return bytes(updated)

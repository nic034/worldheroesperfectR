"""Install the RAM sound extension before the BIOS reset-command cleanup.

The system's command 03h can invoke the FF and timer-A hooks before the
normal init at 0128h. On a BIOS -> cart M1 handoff the extension RAM has
been cleared. Keep the native bank setup and preload the exact same
extension with interrupts still masked by the NMI handler. The normal
init still reloads it after the driver's RAM clear.
"""
from struct import pack

STUB = 0x003B
NATIVE_BANK_SETUP = 0x0053
LOAD_EXT_ENTRY = 0x001C
RESET_BANK_SETUP_CALL = 0x0DBA


def apply_warm_reset_preload(m1):
    """Patch the already extended M1; abort on any uncertain signature."""
    # Tail-jump into the existing bank-8 copy/restore routine, bypassing
    # the normal loader's call to 0167h (which copies native RAM state).
    stub = b'\xcd' + pack('<H', NATIVE_BANK_SETUP)
    stub += bytes((0x18, (LOAD_EXT_ENTRY - (STUB + 5)) & 0xFF))
    expected = (
        (STUB, bytes(5), stub),
        (RESET_BANK_SETUP_CALL, b'\xcd' + pack('<H', NATIVE_BANK_SETUP),
         b'\xcd' + pack('<H', STUB)),
    )
    if m1[0x0019:0x0020] != bytes.fromhex('cd67013e081801'):
        raise ValueError('unexpected extension loader entry')
    if m1[0x0021:0x0028] != bytes.fromhex('db0b2100801801'):
        raise ValueError('unexpected extension loader bank entry')
    if m1[0x0069:0x006E] != bytes.fromhex('3e02db0bc9'):
        raise ValueError('unexpected extension loader bank restore')
    for address, old, new in expected:
        if m1[address:address + len(old)] != old:
            raise ValueError(f'unexpected warm-reset bytes at {address:#06x}')
    for address, old, new in expected:
        m1[address:address + len(old)] = new

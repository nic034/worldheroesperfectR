"""Preserve the stock direction decoder when fixed-ROM padding is reused.

The native lookup at $2CD38 is 32 rows of 16 bytes, all zero in both
supported stock dumps. The Turbo selector and floor resume handler now
occupy some of that space; the original lookup must not read their bytes.
All addresses below are CPU byte addresses in the word-swapped fixed P1.
"""

TABLE = 0x2CD38
TABLE_SIZE = 32 * 16
DECODER = 0x2D2A8
ORIGINAL = bytes.fromhex('43f90002cd3810b10000')
CORRECTED = bytes.fromhex('43f90002cd3810bc0000')


def verify_stock(stock):
    """Assert the original lookup produces zero for every direction/ID."""
    if stock[DECODER:DECODER + len(ORIGINAL)] != ORIGINAL:
        raise ValueError('Unexpected stock direction decoder')
    if stock[TABLE:TABLE + TABLE_SIZE] != bytes(TABLE_SIZE):
        raise ValueError('Stock direction delay table is not all zero')


def apply_direction_delay_fix(rom):
    """Keep the LEA and replace just the indexed MOVE.B with immediate zero."""
    expected = rom[DECODER:DECODER + len(ORIGINAL)]
    if expected not in (ORIGINAL, CORRECTED):
        raise ValueError('Unexpected P1 direction decoder at $2D2A8')
    rom[DECODER:DECODER + len(CORRECTED)] = CORRECTED

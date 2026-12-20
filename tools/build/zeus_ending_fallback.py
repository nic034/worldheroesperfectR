"""Route boss and Death Match endings through fixed ROM before shared credits."""


ZEUS_ENDING_ENTRY = 0x2011C
ZEUS_ENDING_POINTER = 0x2009C + 16 * 4
ORIGINAL_JSR = bytes.fromhex("4eb90000d1c2")
ENDING_CALL = 0x108F4
ENDING_HELPER = 0x2011E
ORIGINAL_PREVIEW_BODY = bytes.fromhex(
    "0000d1c2" "1d7c0001e004" "1d7c0001e104" "4eb90000e7aa"
)
ORIGINAL_PREVIEW_PROLOGUE = bytes.fromhex("48e7fffe")
HELPER = bytes.fromhex(
    "0c2e0002df02"  # cmpi.b #2, $105f02(a6): skip menu bank 1 and Normal bank 0
    "650a"          # bcs.s native call, skipping the bank exit and camera reset
    "4eb9002f9b8e"  # jsr B2_LEAVE_DM: mask IRQ, disable DM, restore bank 0/SR
    "426e020e"      # clr.w $10820e: clear the stale DM camera layer flag
    "4eb900020028"  # jsr native selected-fighter ending after bank 0
    "4e75"          # rts to common credits at $108fa
)
assert len(ORIGINAL_PREVIEW_BODY) + len(ORIGINAL_PREVIEW_PROLOGUE) == len(HELPER) == 26


def apply_zeus_credits_fallback(fixed: bytearray) -> None:
    """Change only the JSR opcode to RTS; reject an unexpected stock image."""
    assert fixed[ZEUS_ENDING_POINTER:ZEUS_ENDING_POINTER + 4] == bytes.fromhex("0002011c"), \
        "Zeus ending pointer changed"
    assert fixed[ZEUS_ENDING_ENTRY:ZEUS_ENDING_ENTRY + 6] == ORIGINAL_JSR, \
        "original Zeus ending JSR changed"
    fixed[ZEUS_ENDING_ENTRY:ZEUS_ENDING_ENTRY + 2] = bytes.fromhex("4e75")


def apply_ending_bank_handoff(fixed: bytearray) -> None:
    """Use the now-unreachable Zeus preview body for a synchronous bank exit."""
    assert fixed[ZEUS_ENDING_ENTRY:ENDING_HELPER] == bytes.fromhex("4e75"), \
        "Zeus RTS must precede ending helper"
    assert fixed[ENDING_HELPER:ENDING_HELPER + 26] == (ORIGINAL_PREVIEW_BODY
                                                        + ORIGINAL_PREVIEW_PROLOGUE), \
        "Zeus preview body changed; fixed helper cave unsafe"
    assert fixed[0x200FC:0x20100] == bytes.fromhex("0002011c"), \
        "secondary Zeus preview pointer changed"
    assert fixed[0x200E8:0x200EC] == bytes.fromhex("000201be"), \
        "next fighter ending entry changed"
    assert fixed[0x2007C:0x2007E] == bytes.fromhex("4e90"), \
        "selected-fighter ending call changed"
    assert fixed[ENDING_CALL:ENDING_CALL + 12] == bytes.fromhex(
        "4eb9000200284eb90002ac98"
    ), "ending and shared-credits calls changed"
    fixed[ENDING_HELPER:ENDING_HELPER + 26] = HELPER
    fixed[ENDING_CALL:ENDING_CALL + 6] = bytes.fromhex("4eb90002011e")

"""Prépare les blocs de VRAM lus par le chargeur du MODE SELECT."""

import struct


SPRITE_COUNT = 381
TILEMAP_WORDS = 64
VRAM_WORDS = 0x8800


def encode_sprite_blocks(raw):
    if len(raw) != VRAM_WORDS * 2:
        raise ValueError(f"capture VRAM : {VRAM_WORDS * 2:#x} octets attendus")

    words = struct.unpack(f">{VRAM_WORDS}H", raw)
    result = bytearray()

    def add_block(address, values):
        result.extend(struct.pack(f">HH{len(values)}H", address, len(values) - 1, *values))

    rows = 0
    for sprite in range(SPRITE_COUNT):
        vertical = words[0x8200 + sprite]
        if not vertical & 0x0040:
            rows = vertical & 0x003F
        if rows == 0:
            continue
        address = sprite * TILEMAP_WORDS
        tilemap = list(words[address:address + TILEMAP_WORDS])
        # Le chargeur écrit en direct dans le LSPC et ne passe pas par tiles.s.
        for attr in range(1, TILEMAP_WORDS, 2):
            tilemap[attr] |= 0x0040
        add_block(address, tilemap)

    # Charger SCB3 en dernier, avec tous les emplacements rendus par le LSPC,
    # pour effacer aussi les sprites de l'écran précédent.
    for address in (0x8000, 0x8400, 0x8200):
        add_block(address, words[address:address + SPRITE_COUNT])

    result.extend(b"\xff\xff")
    return bytes(result)


def load_replay(work):
    prepared = work / "env_vram.bin"
    if prepared.exists():
        return prepared.read_bytes()

    captured = work / "wh2_ms_vram.bin"
    try:
        return encode_sprite_blocks(captured.read_bytes())
    except FileNotFoundError as exc:
        raise ValueError(f"{captured} manquant (ou fournir {prepared})") from exc
    except ValueError as exc:
        raise ValueError(f"{captured} : {exc}") from exc

import struct
import tempfile
import unittest
from pathlib import Path

from check_build import vram_error
from vram import VRAM_WORDS, encode_sprite_blocks, load_replay


def decode_blocks(replay):
    words = struct.unpack(f">{len(replay) // 2}H", replay)
    blocks = {}
    cursor = 0
    while words[cursor] != 0xFFFF:
        address, count_minus_one = words[cursor:cursor + 2]
        start = cursor + 2
        cursor = start + count_minus_one + 1
        blocks[address] = words[start:cursor]
    if cursor != len(words) - 1:
        raise AssertionError("données après le terminateur")
    return blocks


class SpriteReplayTests(unittest.TestCase):
    def test_remap_sticky_columns_and_clear_old_sprites(self):
        words = [0] * VRAM_WORDS
        words[0x8001] = 0x0FFF
        words[0x8201:0x8205] = [0x0102, 0x0040, 0, 0x0041]
        words[0x8401] = 0x0080
        words[64:68] = [0x1234, 0xAB29, 0x5678, 0x0012]
        words[0x8200 + 380] = words[0x8200 + 381] = 1
        words[0x7000] = words[0x8600] = 0x1234
        raw = struct.pack(f">{VRAM_WORDS}H", *words)

        blocks = decode_blocks(encode_sprite_blocks(raw))

        self.assertEqual(list(blocks), [64, 128, 380 * 64, 0x8000, 0x8400, 0x8200])
        self.assertEqual(blocks[64][:4], (0x1234, 0xAB69, 0x5678, 0x0052))
        self.assertEqual(len(blocks[128]), 64)
        self.assertEqual(blocks[0x8000][1], 0x0FFF)
        self.assertEqual(blocks[0x8400][1], 0x0080)
        self.assertEqual(len(blocks[0x8200]), 381)
        self.assertEqual(blocks[0x8200][3], 0)

    def test_prepared_replay_remains_supported(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            self.assertIn("wh2_ms_vram.bin", vram_error(work))
            raw = work / "wh2_ms_vram.bin"
            raw.write_bytes(bytes(VRAM_WORDS * 2 - 2))
            self.assertIn("0x11000 octets", vram_error(work))
            raw.write_bytes(bytes(VRAM_WORDS * 2))
            self.assertIsNone(vram_error(work))
            self.assertEqual(len(decode_blocks(load_replay(work))), 3)

            legacy = work / "env_vram.bin"
            replay = bytes.fromhex("8200 0001 1234 5678 ffff")
            legacy.write_bytes(replay)
            self.assertEqual(load_replay(work), replay)
            self.assertIsNone(vram_error(work))
            legacy.write_bytes(replay[:-2])
            self.assertIn("terminateur", vram_error(work))


if __name__ == "__main__":
    unittest.main()

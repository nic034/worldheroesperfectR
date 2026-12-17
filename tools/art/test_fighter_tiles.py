import unittest

from fighter_tiles import compile_frames
from tiles import decode_tile


def block(color):
    return [[color] * 16 for _ in range(16)]


class FighterTileTests(unittest.TestCase):
    def test_column_major_dedup_and_empty(self):
        top = [a + b for a, b in zip(block(4), block(0))]
        bottom = [a + b for a, b in zip(block(7), block(4))]
        atlas = compile_frames({'walk': block(4), 'idle': top + bottom, 'blank': block(0)})
        frames = dict(atlas.frames)
        self.assertEqual(len(atlas.tiles), 2)
        self.assertEqual(frames['idle'].cells, (0, 1, None, 0))
        self.assertEqual(frames['walk'].cells, (0,))
        self.assertEqual(frames['blank'].cells, (None,))
        self.assertEqual(decode_tile(atlas.tiles[0], 0), block(4))
        self.assertEqual(decode_tile(atlas.tiles[1], 0), block(7))
        self.assertEqual(atlas.references((17, 22))['idle'], (17, 22, None, 17))

    def test_deterministic_order_and_immutable_pixels(self):
        a, b = block(1), block(2)
        first = compile_frames({'B': b, 'A': a})
        second = compile_frames({'A': a, 'B': b})
        self.assertEqual(first, second)
        a[0][0] = 9
        self.assertEqual(decode_tile(first.tiles[0], 0), block(1))

    def test_invalid_frames(self):
        for frame in ({}, {'': block(1)}, {'blank': block(0)},
                      {'bad': block(16)}, {'bad': block(True)}, {'bad': block(1)[:-1]},
                      {'bad': [row[:-1] for row in block(1)]}):
            with self.assertRaises(ValueError):
                compile_frames(frame)

    def test_invalid_physical_addresses(self):
        atlas = compile_frames({'a': block(1), 'b': block(2)})
        for addresses in ([], [1], [1, 1], [1, 0x40000], [1, True], [1, -2]):
            with self.assertRaises(ValueError):
                atlas.references(addresses)

    def test_asymmetric_planar_roundtrip(self):
        pattern = [[(x + 3*y) % 16 for x in range(16)] for y in range(16)]
        atlas = compile_frames({'test': pattern})
        self.assertEqual(decode_tile(atlas.tiles[0], 0), pattern)


if __name__ == '__main__':
    unittest.main()

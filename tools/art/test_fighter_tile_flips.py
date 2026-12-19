import unittest
from fighter_tiles import compile_frames, compile_frames_with_flips, orient_tile
from tiles import decode_tile


def original_tile(i):
    # Four unique positional landmarks make the original orientation asymmetric.
    # Eight binary pixels encode i, away from the landmarks.
    t=[[0]*16 for _ in range(16)]
    t[0][0]=1;t[0][15]=2;t[15][0]=3;t[15][15]=4
    for bit in range(8):
        t[2][2+bit]=5 if i>>bit&1 else 6
    return t


def synthetic_frames(n=128):
    return {f'frame-{i:03d}-{flags}':orient_tile(original_tile(i),flags)
            for i in range(n) for flags in range(4)}


class TestFlips(unittest.TestCase):
    def test_lossless_128_orbits(self):
        frames=synthetic_frames()
        exact=compile_frames(frames)
        compact=compile_frames_with_flips(frames)
        self.assertEqual(len(exact.tiles),512)
        self.assertEqual(len(compact.tiles),128)
        for name,frame in compact.frames:
            c=frame.cells[0]
            self.assertEqual(orient_tile(decode_tile(compact.tiles[c.ordinal],0),c.flags),frames[name])

    def test_order_and_transparency(self):
        a,b=original_tile(0),original_tile(1)
        frame=[x+y for x,y in zip(a,b)]+[[0]*16+z for z in orient_tile(a,3)]
        compact=compile_frames_with_flips({'grid':frame})
        f=compact.frames[0][1]
        self.assertEqual((f.columns,f.rows),(2,2))
        self.assertIsNone(f.cells[1])
        self.assertEqual(f.cells[0].ordinal,f.cells[3].ordinal)
        self.assertNotEqual(f.cells[0].ordinal,f.cells[2].ordinal)
        self.assertEqual(f.cells[0].flags^f.cells[3].flags,3)

    def test_scb1_attributes_high_tile_bits(self):
        a=compile_frames_with_flips(synthetic_frames(1))
        refs=a.references([0x3ffff])
        words=a.scb1_words([0x3ffff],0xab)
        for name,cells in refs.items():
            tile,flags=cells[0]
            low,attr=words[name][0]
            self.assertEqual(tile,0x3ffff)
            self.assertEqual(low,0xffff)
            self.assertEqual(attr,0xab30|flags)
            self.assertEqual(attr&12,0)
        for ids in ([0x40000],[-1],[True],[]):
            with self.assertRaises(ValueError): a.references(ids)
        with self.assertRaises(ValueError): a.scb1_words([0],256)

    def test_determinism_and_no_false_merge(self):
        f={str(i):original_tile(i) for i in range(20)}
        a=compile_frames_with_flips(f)
        self.assertEqual(len(a.tiles),20)
        self.assertEqual(a,compile_frames_with_flips(dict(reversed(list(f.items())))))
        sym=compile_frames_with_flips({'sym':[[1]*16 for _ in range(16)]})
        self.assertEqual(sym.frames[0][1].cells[0].flags,0)

    def test_bad_pixels_and_flags(self):
        with self.assertRaises(ValueError):compile_frames_with_flips({'bad':[[16]*16]*16})
        with self.assertRaises(ValueError):orient_tile(original_tile(0),4)


if __name__=='__main__':unittest.main()

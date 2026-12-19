import unittest
from dataclasses import replace
from fighter_tiles import compile_frames_with_flips,orient_tile
from fighter_tile_reuse import TileGrant,plan_tiles,digest
from tiles import decode_tile,encode_tile


def motif(n):
    return [[(x*3+y*5+x*y+n*(x+1))%15+1 for x in range(16)] for y in range(16)]


def fixture():
    frames={f'{i}-{f}':orient_tile(motif(i),f) for i in range(3) for f in range(4)}
    atlas=compile_frames_with_flips(frames)
    s=bytearray(16*128);c=bytearray(s)
    for data in (s,c):
        encode_tile(data,3,orient_tile(motif(0),3))
    # A match in only one layout must never be treated as reusable.
    encode_tile(s,4,motif(1))
    s,c=bytes(s),bytes(c)
    def grant(a,b,kind):
        return TileGrant(a,b,kind,digest(s),digest(c),digest(b'original fixture grant'))
    return frames,atlas,s,c,(grant(3,5,'reuse'),grant(8,10,'write'))


class ReuseTest(unittest.TestCase):
    def test_exact_common_reuse_and_flipped_render(self):
        frames,a,s,c,g=fixture()
        p=plan_tiles(a,s,c,g)
        self.assertEqual(p.reused,(3,))
        self.assertEqual(len(p.writes),2)
        self.assertEqual(set(p.indices),{3,8,9})
        self.assertEqual(p,plan_tiles(a,s,c,reversed(g)))
        for name,frame in p.atlas.frames:
            cell=frame.cells[0]
            self.assertEqual(orient_tile(decode_tile(p.atlas.tiles[cell.ordinal],0),cell.flags),frames[name])
        for name,words in p.scb1_words(123).items():
            low,attr=words[0]
            self.assertIn(low,p.indices)
            self.assertEqual(attr>>8,123)
            self.assertEqual(attr&12,0)

    def test_no_grant_and_capacity_fail_closed(self):
        _,a,s,c,g=fixture()
        for grants in ((),g[:1],g[1:]):
            with self.assertRaisesRegex(ValueError,'capacity'):
                plan_tiles(a,s,c,grants)

    def test_protected_and_stale_grants(self):
        _,a,s,c,g=fixture()
        with self.assertRaisesRegex(ValueError,'protected'):
            plan_tiles(a,s,c,g,excluded=((4,6),))
        with self.assertRaisesRegex(ValueError,'fingerprint'):
            plan_tiles(a,s,c,(replace(g[0],standard_sha256='0'*64),g[1]))
        with self.assertRaisesRegex(ValueError,'overlapping'):
            plan_tiles(a,s,c,(g[0],replace(g[1],first=4)))
        with self.assertRaisesRegex(ValueError,'blank'):
            plan_tiles(a,s,c,(replace(g[0],kind='write'),g[1]))

    def test_all_reused_no_write(self):
        frames={'a':motif(0),'b':orient_tile(motif(0),1)}
        a=compile_frames_with_flips(frames)
        s=bytearray(512);encode_tile(s,2,orient_tile(motif(0),2));s=bytes(s)
        g=TileGrant(2,3,'reuse',digest(s),digest(s),'1'*64)
        p=plan_tiles(a,s,s,(g,))
        self.assertEqual(p.indices,(2,))
        self.assertEqual(p.writes,())
        for name,f in p.atlas.frames:
            self.assertEqual(orient_tile(decode_tile(p.atlas.tiles[0],0),f.cells[0].flags),frames[name])

    def test_lowest_matching_tile_and_no_implicit_reuse(self):
        a=compile_frames_with_flips({'x':motif(0)})
        s=bytearray(1024)
        for i in (1,2,3):encode_tile(s,i,motif(0))
        s=bytes(s)
        g=TileGrant(2,4,'reuse',digest(s),digest(s),'1'*64)
        p=plan_tiles(a,s,s,(g,))
        self.assertEqual(p.indices,(2,))


if __name__=='__main__':unittest.main()

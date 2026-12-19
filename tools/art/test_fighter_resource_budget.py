from pathlib import Path
import tempfile
import unittest

from PIL import Image
from fighter_resource_budget import load_frames,budget
from fighter_tiles import orient_tile


def original():
    return [[(x*3+y*5+x*y)%15+1 for x in range(16)] for y in range(16)]


def png(path,rows,palette=None,transparent=0):
    im=Image.new('P',(len(rows[0]),len(rows)))
    im.putpalette(palette or list(range(48))+[0]*720)
    im.putdata([v for row in rows for v in row])
    im.save(path,transparency=transparent)


class BudgetTests(unittest.TestCase):
    def test_lossless_tile_budget_and_ceiling(self):
        pattern=original()
        frames={str(i):orient_tile(pattern,i) for i in range(4)}
        frames['duplicate']=pattern
        frames['blank']=[[0]*16 for _ in range(16)]
        r=budget(frames,1)
        self.assertEqual((r['visible_tile_occurrences'],r['transparent_tile_cells']),(5,1))
        self.assertEqual((r['undeduplicated_visible_bytes'],r['exact_tile_bytes'],r['flip_tile_bytes']),(640,512,128))
        self.assertEqual(r['unallocated_margin_tiles'],0)
        self.assertTrue(r['fits_provisional_ceiling'])
        self.assertFalse(r['ownership_verified'])
        self.assertFalse(r['activation_allowed'])
        self.assertFalse(budget(frames,0)['fits_provisional_ceiling'])

    def test_png_import_preserves_exact_indices(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/'a.png',Path(d)/'b.png'
            png(a,original());png(b,orient_tile(original(),2))
            frames=load_frames([b,a])
            self.assertEqual(frames['a.png'],original())
            self.assertEqual(budget(frames)['unique_flip_tiles'],1)

    def test_wrong_palette_or_transparency_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=Path(d)/'a.png',Path(d)/'b.png'
            png(a,original());png(b,original(),palette=[255]*768)
            with self.assertRaisesRegex(ValueError,'palette indices differ'):load_frames([a,b])
            png(b,original(),transparent=1)
            with self.assertRaisesRegex(ValueError,'transparency'):load_frames([b])

    def test_bad_pixels_and_geometry(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.png'
            png(p,[[16]*16]*16)
            with self.assertRaisesRegex(ValueError,'index exceeds'):load_frames([p])
            png(p,[[1]*17]*16)
            with self.assertRaisesRegex(ValueError,'tile-aligned'):load_frames([p])
            Image.new('RGB',(16,16)).save(p)
            with self.assertRaisesRegex(ValueError,'indexed PNG'):load_frames([p])

    def test_empty_or_invalid_ceiling(self):
        for v in (-1,True,0x40001):
            with self.assertRaisesRegex(ValueError,'ceiling'):budget({'zero':original()},v)
        with self.assertRaisesRegex(ValueError,'visible'):budget({'zero':[[0]*16]*16})
        with self.assertRaisesRegex(ValueError,'required'):load_frames([])


if __name__=='__main__':unittest.main()

import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from zipfile import ZipFile
from roster_flip_bench import fixture, original
from tiles import decode_tile
from fighter_tiles import orient_tile


class TestFlipFixture(unittest.TestCase):
    def test_diagnostic_zip_roundtrip(self):
        with TemporaryDirectory() as d:
            out=Path(d)/'fixture'
            x=fixture(out)
            with ZipFile(out/'roms/whprdiag.zip') as archive:
                self.assertIsNone(archive.testzip())
                sprites=archive.read('diag-c.bin')
            self.assertEqual((x['exact_tiles'],x['compact_tiles']),(4,1))
            for i,(exact,attr,compact,cattr) in enumerate(x['rows']):
                self.assertEqual(decode_tile(sprites,exact),orient_tile(original(),i))
                self.assertEqual(orient_tile(decode_tile(sprites,compact),cattr&3),
                                 orient_tile(original(),i))
                self.assertEqual((attr,cattr&0xfffc),(0x100,0x100))


if __name__=='__main__':unittest.main()

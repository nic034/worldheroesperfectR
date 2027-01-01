import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image
from dm_field_scene_check import quote_delta, mesh_geometry, electric_metrics

class SceneChecks(unittest.TestCase):
    def test_dialogue_only(self):
        with TemporaryDirectory() as tmp:
            a,b=(Path(tmp)/label for label in ('a','b'))
            a.mkdir();b.mkdir()
            image=Image.new('RGB',(320,224))
            image.save(b/'pair.png')
            image.putpixel((319,160),(20,30,40))
            image.save(a/'pair.png')
            self.assertEqual(len(quote_delta(a,b)['changes']),1)
            image.putpixel((300,160),(20,30,40))
            image.save(a/'pair.png')
            with self.assertRaises(ValueError): quote_delta(a,b)
            (b/'pair.png').unlink()
            with self.assertRaises(ValueError): quote_delta(a,b)

    def test_mesh_complete_and_hole(self):
        rows=[{'t':str(t),'column':str(n),'scb2':'0f00','scb3':'0020' if n<21 else '0000','scb4':f'{(n-1)*16<<7:04x}'}
              for t in range(1,1100) for n in range(1,22)]
        self.assertEqual(mesh_geometry(rows)['bad_coverage_frames'],0)
        rows[0]['scb3']='0000'
        self.assertEqual(mesh_geometry(rows)['bad_coverage_frames'],1)
        with self.assertRaises(ValueError): mesh_geometry(rows[:-1])

    def test_audio_prefix(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)
            with (path/'scene.csv').open('w',newline='') as f:
                w=csv.writer(f);w.writerow(['stage','frame','p1state','p2state'])
                w.writerows(['1a',n,'ce','04'] for n in range(1499))
            def commands(values):
                with (path/'satellite-audio.csv').open('w',newline='') as f:
                    w=csv.writer(f);w.writerow(['frame','event','value'])
                    w.writerows([1,'send',v] for v in values)
                    w.writerows([1,'dispatch',v] for v in ('a3','aa','c0'))
            commands(['04','a3','04','aa','04','c0'])
            self.assertEqual(electric_metrics(path)['invalid_prefixes'],0)
            commands(['a3','04','aa','04','c0','04'])
            self.assertEqual(electric_metrics(path)['invalid_prefixes'],1)
            self.assertTrue(electric_metrics(path)['unfinished_prefix'])

if __name__=='__main__': unittest.main()

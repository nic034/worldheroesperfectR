import struct
import unittest
import roster_capacity_bench as b


class CapacityFixtureTest(unittest.TestCase):
    def test_guarded_words_and_physical_mapping(self):
        image = bytearray(b._program())
        b.install(image)
        self.assertEqual(len(image), 8 << 20)
        for selector in (None,*range(7)):
            for i,s in enumerate(b.spans(selector)):
                a,z = b.physical(s)
                words = struct.unpack_from('>'+'H'*((z-a)//2+2),image,a-2)
                self.assertEqual(words,tuple(range(b.seed(selector,i),b.seed(selector,i)+len(words))))
        self.assertEqual(b.physical(b.spans(None)[-1])[1]+2, 1<<20)
        self.assertEqual(b.spans(6)[-1].end+2,0x2f7800)

    def test_runner_and_oracle(self):
        src,counts = b.source()
        self.assertEqual(len(counts),15)
        self.assertEqual(sum(counts),17823)
        self.assertEqual(counts[0],1041)
        self.assertIn('move.w #6,0x2ffff0',src)
        wrong,_ = b.source(True)
        self.assertEqual(wrong,src.replace('move.w #0,0x2ffff0','move.w #1,0x2ffff0',1))

    def test_negative_controls_and_exact_counts(self):
        _,counts = b.source()
        for mode,groups,expected in [
            ('positive',15,counts+[0]),
            ('bad_guard',1,[0]*16),
            ('wrong_bank',2,[counts[0]]+[0]*15),
            ('bad_tail',2,[counts[0],counts[1]-1]+[0]*14),
        ]:
            manifest = {'mode':mode,'expected_counts':counts}
            result = {'magic':b.PASS if mode=='positive' else b.FAIL,
                      'failure':0 if mode=='positive' else 1,'group':groups,
                      'completed':sum(expected),'group_counts':expected}
            b.qualify(manifest,result)
            with self.assertRaises(ValueError):
                b.qualify(manifest,dict(result,completed=result['completed']+1))
            with self.assertRaises(ValueError):
                b.qualify(manifest,dict(result,group_counts=[0]*16) if mode!='bad_guard'
                          else dict(result,group_counts=[1]+[0]*15))


if __name__ == '__main__':
    unittest.main()

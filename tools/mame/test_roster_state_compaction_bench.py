import unittest
from roster_state_compaction_bench import records, RECORD, qualify, bases
from roster_state_compaction import synthetic_row
from roster_emulator_bench import PASS, FAIL


class TestBench(unittest.TestCase):
    def test_oracle_including_high_word_and_guards(self):
        row=synthetic_row(185)
        data,count=records(row)
        self.assertEqual(count,960)
        cases=list(RECORD.iter_unpack(data))
        for i in range(384):
            self.assertEqual(cases[i][:3],(0xcab00000|i,row.classes[i],row.pointers[i]))
        self.assertEqual(cases[-1][:3],(0xcab0ffff,0xffffffff,0))
        self.assertEqual(len(cases),count)

    def test_noncontiguous_bases(self):
        ix,db=bases(185,False,54,0x60000)
        self.assertEqual(ix,(0x60000,0x60200))
        self.assertEqual(db,(0x60400,0x60500,0x60600,0x60700))

    def test_qualification_requires_exact_negative_sentinel_and_counts(self):
        manifest={'groups':[{'kind':'plain','n':96,'cases':960},
                            {'kind':'packed','n':64,'cases':960}], 'negative':True}
        result={'magic':FAIL,'failure':1,'group':2,'completed':960,
                'group_counts':[960]+[0]*15,'d0':0xffffffff,'base':0}
        qualify(manifest,result)
        for k,v in [('d0',0),('base',2),('completed',961),('magic',PASS)]:
            with self.assertRaises(ValueError):qualify(manifest,dict(result,**{k:v}))
        result={'magic':PASS,'failure':0,'group':2,'completed':1920,'group_counts':[960,960]+[0]*14}
        qualify(dict(manifest,negative=False),result)


if __name__=='__main__':unittest.main()

import copy
import unittest
from compare_combat_baseline import compare

def fixture(stage='18'):
    return {'mame_version':'0.276','target_video_hz':59.185606,'mirror':False,
        'defense':'guard','turbo_movement':False,'native_turbo':None,'packed_palettes':False,
        'rom_sha256':'a'*64,'results':[{'case':'sample','profile':'aes:unibios40','mode':'dm',
        'stage':stage,'side':1,'status':'PASS','frames':358,'fighter':11,'special_states':['104'],
        'zero_update_frames':20,'double_update_frames':0,'frames_without_video_irq_ack':0,
        'zero_update_special_frames':6,'p95_update_offset_cycles':187000,'max_update_offset_cycles':200000}]}

class ComparisonTests(unittest.TestCase):
    def test_equal_or_improved_and_new_rom(self):
        a,b=fixture(),fixture();b['rom_sha256']='b'*64;b['results'][0]['zero_update_frames']-=1
        self.assertEqual(compare([a],[b])['status'],'PASS')

    def test_regressions_even_when_replay_passes(self):
        a,b=fixture(),fixture()
        for key in ('zero_update_frames','double_update_frames','frames_without_video_irq_ack','zero_update_special_frames','p95_update_offset_cycles','max_update_offset_cycles'):
            q=copy.deepcopy(b);q['results'][0][key]+=1
            r=compare([a],[q]);self.assertEqual(r['status'],'FAIL')
            self.assertEqual(r['results'][0]['regressions'][0]['field'],key)

    def test_incomplete_or_duplicate_scenarios(self):
        a,b=fixture(),fixture('16')
        with self.assertRaisesRegex(ValueError,'omitted'):compare([a,b],[a])
        r=compare([a,b],[a],allow_subset=True);self.assertEqual(r['status'],'PASS');self.assertTrue(r['subset'])
        with self.assertRaisesRegex(ValueError,'duplicate'):compare([a],[a,a])
        with self.assertRaisesRegex(ValueError,'unexpected'):compare([a],[b],allow_subset=True)

    def test_failed_or_changed_execution(self):
        a,b=fixture(),fixture();b['results'][0]['status']='FAIL'
        with self.assertRaises(ValueError):compare([a],[b])
        b=fixture();b['results'][0]['special_states']=['105']
        self.assertEqual(compare([a],[b])['status'],'FAIL')
        b=fixture();b['results'][0]['frames']=359
        self.assertEqual(compare([a],[b])['status'],'FAIL')

    def test_inconsistent_config_or_invalid_metrics(self):
        a,b=fixture(),fixture();b['native_turbo']='p1'
        with self.assertRaisesRegex(ValueError,'configurations differ'):compare([a],[b])
        for bad in (True,-1,359):
            b=fixture();b['results'][0]['zero_update_frames']=bad
            with self.assertRaises(ValueError):compare([a],[b])
        b=fixture();b['results'][0]['max_update_offset_cycles']=float('nan')
        with self.assertRaises(ValueError):compare([a],[b])

if __name__=='__main__':unittest.main()

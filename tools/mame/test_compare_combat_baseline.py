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

class ExtendedComparisonTests(unittest.TestCase):
    def extended(self):
        report=fixture();report['phase_trace']=True
        r=report['results'][0]
        r['phases']={'frames':358,'event_count':18000,'max_update_interval_cycles':408000,
                     'updated':{'frames':338,'max_single_ack_to_write_cycles':728},
                     'missed':{'frames':20,'max_single_ack_to_write_cycles':754}}
        r['raster']={'max_px':3,'bad_frames_gt8':0,'skipped':10,'outside_table_writes':0,
                     'measured_frames':359,'samples':10000}
        return report

    def test_strict_phase_and_raster(self):
        a,b=self.extended(),self.extended()
        self.assertEqual(compare([a],[b],phase_gate=True,raster_gate=True)['status'],'PASS')
        b['results'][0]['phases']['max_update_interval_cycles']+=1
        b['results'][0]['raster']['max_px']+=1
        result=compare([a],[b],phase_gate=True,raster_gate=True)
        self.assertEqual(result['status'],'FAIL')
        self.assertEqual({r['field'] for r in result['results'][0]['regressions']},
                         {'max_update_interval_cycles','raster.max_px'})

    def test_ack_and_skip_and_coverage_regression(self):
        a,b=self.extended(),self.extended()
        b['results'][0]['phases']['missed']['max_single_ack_to_write_cycles']=800
        b['results'][0]['raster']['skipped']+=1
        b['results'][0]['raster']['measured_frames']-=1
        r=compare([a],[b],phase_gate=True,raster_gate=True)['results'][0]
        self.assertEqual({x['field'] for x in r['regressions']},
                         {'max_single_ack_to_write_cycles','raster.skipped','raster.measured_frames'})

    def test_missing_and_invalid_observers(self):
        a=self.extended()
        with self.assertRaisesRegex(ValueError,'explicitly traced'):
            compare([a],[fixture()],phase_gate=True)
        b=self.extended();del b['results'][0]['phases']
        with self.assertRaisesRegex(ValueError,'missing phase'):
            compare([a],[b],phase_gate=True)
        b=self.extended();del b['results'][0]['raster']
        with self.assertRaisesRegex(ValueError,'missing raster'):
            compare([a],[b],raster_gate=True)
        for key in ('max_update_interval_cycles','event_count'):
            b=self.extended();b['results'][0]['phases'][key]=True
            with self.assertRaises(ValueError):compare([a],[b],phase_gate=True)
        b=self.extended();b['results'][0]['phases']['missed']['frames']=19
        with self.assertRaisesRegex(ValueError,'incomplete phase partition'):
            compare([a],[b],phase_gate=True)
        b=self.extended();b['results'][0]['raster']['measured_frames']=1
        with self.assertRaisesRegex(ValueError,'coverage'):
            compare([a],[b],raster_gate=True)
        b=self.extended();b['results'][0]['raster']['outside_table_writes']=1
        with self.assertRaisesRegex(ValueError,'out-of-table'):
            compare([a],[b],raster_gate=True)

    def test_palette_observer_presence(self):
        a,b=self.extended(),self.extended()
        a['results'][0]['raster']['reserved_palette_writes']=0
        with self.assertRaisesRegex(ValueError,'coverage/configuration'):
            compare([a],[b],raster_gate=True)
        b['results'][0]['raster']['reserved_palette_writes']=1
        with self.assertRaisesRegex(ValueError,'palette'):
            compare([a],[b],raster_gate=True)


if __name__=='__main__':unittest.main()

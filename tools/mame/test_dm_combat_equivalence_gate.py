import tempfile
import unittest
from pathlib import Path
from dm_combat_equivalence_gate import compare, FIELDS


class CombatEquivalenceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.a=Path(self.temp.name)/'a.csv'
        self.b=Path(self.temp.name)/'b.csv'
        self.normal=(4,4,0,0,119,119)
        self.hit=(104,12,10,0,119,110)
        self.make(self.a,[self.normal,self.normal,self.hit])

    def make(self,p,rows):
        p.write_text(','.join(('t',*FIELDS))+'\n'+'\n'.join(
            ','.join(map(str,(i,*row))) for i,row in enumerate(rows,1))+'\n')

    def test_repeated_video_frame_does_not_change_logical_sequence(self):
        self.make(self.b,[self.normal,self.hit,self.hit])
        self.assertEqual('PASS',compare(self.a,self.b,min_frames=3)['status'])

    def test_damage_difference_is_not_equivalent(self):
        self.make(self.b,[self.normal,self.normal,(*self.hit[:-1],109)])
        r=compare(self.a,self.b,min_frames=3)
        self.assertEqual('NOT_EQUIVALENT',r['status'])
        self.assertEqual(1,r['groups']['damage']['first_difference'])

    def test_attack_difference_is_not_equivalent(self):
        self.make(self.b,[self.normal,self.normal,(105,*self.hit[1:])])
        r=compare(self.a,self.b,min_frames=3)
        self.assertEqual('NOT_EQUIVALENT',r['status'])
        self.assertIsNone(r['groups']['damage']['first_difference'])

    def test_missing_frame_is_incomplete(self):
        self.make(self.b,[self.normal,self.normal,self.hit])
        self.b.write_text(self.b.read_text().replace('\n2,','\n4,'))
        self.assertEqual('INCOMPLETE',compare(self.a,self.b,min_frames=3)['status'])

    def test_length_must_match(self):
        self.make(self.b,[self.normal,self.hit])
        self.assertEqual('INCOMPLETE',compare(self.a,self.b,min_frames=2)['status'])

    def test_short_trace_is_incomplete(self):
        self.make(self.b,[self.normal,self.normal,self.hit])
        self.assertEqual('INCOMPLETE',compare(self.a,self.b)['status'])

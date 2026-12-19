import unittest
from dataclasses import replace
from roster_animation_codec import Animation,State,Cue,Command,encode,tick,assembly

def fixture():
    idle=Cue(3,0,0)
    windup=Cue(2,1,1)
    active=Cue(1,2,1,0)
    recover=Cue(4,3,0)
    # Exact shared timelines and suffixes; long duration and 0xff sentinel.
    states=(State((idle,),0),State((windup,active,recover),0),
            State((active,recover),0),State((windup,active,recover),2),
            State((Cue(255,255,255),),0))
    return Animation(states,(Command(0,1,1),Command(0,2,3),Command(0,3,4),
                             Command(1,2,2),Command(4,1,0)),256,256,1)

class CodecTest(unittest.TestCase):
    def test_lossless(self):
        a=fixture()
        for indexed in (True,False):
            p=encode(a,indexed=indexed)
            self.assertEqual(p.roundtrip(),(a.states,a.commands))
            self.assertEqual(p.directory[4:6],p.directory[12:14])
            self.assertEqual(p.size,sum(map(len,(p.directory,p.commands,p.stream,p.dictionary))))
            self.assertEqual(len(p.stream)%2,0)

    def test_tick_sequence(self):
        a=fixture()
        self.assertEqual(tick(a,0,0,0,1),(1,0,1,0x020101ff))
        self.assertEqual(tick(a,1,0,1,0),(1,1,0,0x020101ff))
        self.assertEqual(tick(a,1,1,0,0),(1,2,0,0x01020100))
        self.assertEqual(tick(a,1,2,3,0),(0,0,0,0x040300ff))
        self.assertEqual(tick(a,4,0,254,0),(0,0,0,0xffffffff))
        self.assertEqual(tick(a,4,0,254,1),(0,0,1,0x030000ff))

    def test_reject_bad_cursor(self):
        for args in ((5,0,0,0),(0,1,0,1),(0,0,3,1),(0,0,0,256),(-1,0,0,0),
                     (0,0,0,True)):
            with self.subTest(args=args), self.assertRaises(ValueError):tick(fixture(),*args)

    def test_missing_resource_and_zero_duration(self):
        a=fixture()
        for c in (Cue(0,0,0),Cue(1,0,0,1),Cue(1,256,0),Cue(1,0,256),Cue(1,0,0,254)):
            states=(State((c,),0),*a.states[1:])
            with self.subTest(c=c),self.assertRaises(ValueError):encode(replace(a,states=states),indexed=True)

    def test_duplicate_event(self):
        a=fixture()
        with self.assertRaises(ValueError):encode(replace(a,commands=a.commands+(Command(0,1,2),)),indexed=True)

    def test_invalid_event_and_successor(self):
        a=fixture()
        for c in (Command(0,0,1),Command(5,1,0),Command(0,1,5),Command(0,256,0)):
            with self.assertRaises(ValueError):replace(a,commands=(c,)).validate()
        with self.assertRaises(ValueError):replace(a,states=(State(a.states[0].cues,5),*a.states[1:])).validate()

    def test_reachability_and_return(self):
        a=Animation((State((Cue(1,0,0),),0),State((Cue(1,0,0),),1)),(),1,1,0)
        with self.assertRaisesRegex(ValueError,'unreachable'):a.validate()
        with self.assertRaisesRegex(ValueError,'return to idle'):replace(a,commands=(Command(0,1,1),)).validate()

    def test_dictionary_limit_and_raw_fallback(self):
        a=Animation((State(tuple(Cue(i,0,0) for i in range(1,256)),1),
                     State((Cue(1,1,0),Cue(2,1,0)),0)),(),2,1,0)
        with self.assertRaisesRegex(ValueError,'dictionary'):encode(a,indexed=True)
        self.assertEqual(encode(a,indexed=False).roundtrip()[0],a.states)

    def test_assembly_alignment(self):
        p=encode(fixture(),indexed=True)
        with self.assertRaises(ValueError):assembly(p,1,2,4,6)
        self.assertIn('load_cue:',assembly(p,0x90000,0x91000,0x92000,0x93000))

    def test_maximum_frame_and_state(self):
        states=tuple(State((Cue(1,i,0),), (i+1)%256) for i in range(256))
        p=encode(Animation(states,(),256,1,0),indexed=True)
        self.assertEqual(p.cue(255,0),Cue(1,255,0))
        self.assertEqual(len(p.dictionary),1024)

    def test_full_overlap_suffix(self):
        a=Animation((State((Cue(1,0,0),Cue(2,0,0),Cue(3,0,0)),1),
                       State((Cue(2,0,0),Cue(3,0,0),Cue(4,0,0)),0)),(),1,1,0)
        self.assertEqual(len(encode(a,indexed=False).stream),16)
        self.assertEqual(len(encode(a,indexed=True).stream),4)

if __name__=='__main__':unittest.main()

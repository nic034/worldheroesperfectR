import unittest
from dataclasses import replace
from roster_animation_codec import Animation,State,Cue,Command,encode,tick,assembly,encode_optimized,encode_searchable,overlap_stream,encode_tuned,validate_command_table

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

    def test_optimized_directory_and_lossless_layout(self):
        for indexed in (True,False):
            a=fixture()
            new=encode_optimized(a,indexed=indexed)
            old=encode_searchable(a,indexed=indexed)
            self.assertEqual(new.directory_format,'short')
            self.assertEqual(new.roundtrip(),old.roundtrip())
            self.assertLess(new.size,old.size)
            self.assertEqual(new,encode_optimized(a,indexed=indexed))
            idle=replace(a,states=tuple(replace(s,successor=0) for s in a.states))
            new=encode_optimized(idle,indexed=indexed)
            self.assertEqual(new.directory_format,'idle')
            self.assertEqual(new.roundtrip(),encode_searchable(idle,indexed=indexed).roundtrip())

    def test_wide_fallback_and_255_boundary(self):
        cues=tuple(Cue(1,i,0) for i in range(4))
        for lengths,expected in (((255,1,1),'wide'),((254,1,1),'short')):
            a=Animation(tuple(State((c,)*n,(i+1)%3) for i,(c,n) in enumerate(zip(cues,lengths))),
                        (),4,1,0)
            for indexed in (True,False):
                p=encode_optimized(a,indexed=indexed)
                self.assertEqual(p.directory_format,expected)
                self.assertEqual(p.roundtrip(),(a.states,a.commands))

    def test_overlap_can_reorder_without_cue_misalignment(self):
        self.assertEqual(len(overlap_stream([b'abc',b'cde',b'eab'],1)),6)
        seqs=[b'abcdEFGH',b'EFGHijkl',b'ijklmnop']
        p=overlap_stream(seqs,4)
        self.assertEqual(p,b'abcdEFGHijklmnop')

    def test_compact_rejects_bad_directory(self):
        p=encode_optimized(fixture(),indexed=True)
        for directory in (p.directory[:-1],bytes((255,255,255))+p.directory[3:]):
            with self.assertRaises(ValueError):
                assembly(replace(p,directory=directory),0x90000,0x91000,0x92000,0x93000)

    def test_tuned_hot_prefix_and_aligned_tail(self):
        for count in (0,1,7,8,9,255):
            a=Animation((State((Cue(1,0,0),),0),),
                        tuple(Command(0,i,0) for i in range(count,0,-1)),1,1,0)
            for indexed in (False,True):
                old=encode_optimized(a,indexed=indexed)
                p=encode_tuned(a,indexed=indexed)
                self.assertEqual(p.roundtrip(),old.roundtrip())
                self.assertEqual(len(old.commands)-len(p.commands),min(8,count)//2*2)
                self.assertEqual(len(p.commands)%2,0)
                self.assertEqual(p.command_format,'hot3')
                validate_command_table(p)
                if count>8:self.assertEqual(p.command_offsets()[8]%2,0)
                src=assembly(p,0x90000,0x91000,0x92000,0x93000,search='binary')
                self.assertIn('swap %d6',src)
                if indexed:self.assertIn('moveq #0,%d6',src)
                if count:self.assertIn('addq.l #3,%a1',src)

    def test_tuned_padding_and_invalid_layout(self):
        a=Animation((State((Cue(1,0,0),),0),),(Command(0,1,0),),1,1,0)
        p=encode_tuned(a,indexed=True)
        for data in (p.commands[:-1],p.commands[:-1]+b'\x01',b'\x01'+p.commands[1:]):
            with self.assertRaises(ValueError):validate_command_table(replace(p,commands=data))
        with self.assertRaisesRegex(ValueError,'hybrid'):assembly(p,0x90000,0x91000,0x92000,0x93000)

if __name__=='__main__':unittest.main()

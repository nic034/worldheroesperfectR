import unittest
from dataclasses import replace
from roster_animation_performance import (workload, key_coverage, command_model,
    timed,bulk,chain,comparison,qualify,RECORD)
from roster_animation_codec import encode,encode_searchable,assembly,HOT_COMMANDS
from roster_animation_bench import ORIGINS,HELPER,runner
from roster_emulator_bench import PASS,FAIL

class PerformanceTests(unittest.TestCase):
    def test_canonical_sort_and_roundtrip(self):
        a=workload('normal')
        old=encode(a,indexed=True); new=encode_searchable(a,indexed=True)
        self.assertEqual(old.size,new.size)
        self.assertEqual(old.roundtrip()[0],new.roundtrip()[0])
        self.assertEqual(set(old.roundtrip()[1]),set(new.roundtrip()[1]))
        self.assertEqual(new.roundtrip()[1],a.commands[:HOT_COMMANDS]+tuple(sorted(a.commands[HOT_COMMANDS:],key=lambda c:(c.state,c.event))))
        # Invert two records in the sorted tail, retaining unique keys.
        c=new.commands; i=HOT_COMMANDS*4
        with self.assertRaisesRegex(ValueError,'strictly sorted'):
            assembly(replace(new,commands=c[:i]+c[i+4:i+8]+c[i:i+4]+c[i+8:]),*ORIGINS,search='binary')

    def test_all_unsigned_keys_and_bound(self):
        for name in ('normal','maximum','empty','single'):
            with self.subTest(name=name):
                a=workload(name); result=key_coverage(a)
                self.assertEqual(result['keys'],65536)
                self.assertLessEqual(result['max_key_comparisons'],HOT_COMMANDS+8)
        p=encode_searchable(workload('maximum'),indexed=True)
        self.assertEqual(command_model(p,0xffff)[0],0)
        self.assertEqual(command_model(p,0x8001)[0],None)

    def test_maximum_cursor_and_rule_workload(self):
        a=workload('maximum')
        self.assertEqual((len(a.states),len(a.commands),len(a.states[255].cues)),(256,255,255))
        self.assertEqual(a.states[255].cues[254].duration,255)
        rows=[RECORD.unpack(r) for r in bulk(a,'maximum')]
        self.assertIn((255,254,254,0,0,0,0,0xffffffff,1),rows)
        self.assertTrue(any(r[0]==255 and r[3]==255 and r[-1]==1 for r in rows))
        self.assertTrue(any(r[2]==65535 and r[-1]==0 for r in rows))
        self.assertEqual(len(rows),len(set(rows)))

    def test_trace_and_timed_cases(self):
        for name in ('normal','maximum','empty','single'):
            a=workload(name);rows=[RECORD.unpack(r) for r in chain(a)]
            self.assertEqual(len(rows),1024)
            self.assertTrue(all(r[-1]==1 for r in rows))
            for x,y in zip(rows,rows[1:]):self.assertEqual(x[4:7],y[:3])
        labels=[k for k,_ in timed(workload('maximum'))]
        self.assertIn('last_key',labels);self.assertIn('missing_high',labels)

    def test_reject_malformed_canonical_table(self):
        p=encode_searchable(workload('normal'),indexed=True)
        for q in (replace(p,command_count=256),replace(p,commands=p.commands[:-1]),
                  replace(p,commands=p.commands[:4]+p.commands[:4]+p.commands[8:]),
                  replace(p,commands=p.commands[:2]+b'\xff'+p.commands[3:]),
                  replace(p,commands=p.commands[:3]+b'\x01'+p.commands[4:])):
            with self.subTest(q=q),self.assertRaises(ValueError):assembly(q,*ORIGINS,search='binary')
        with self.assertRaises(ValueError):assembly(p,*ORIGINS,search='unknown')

    def test_strict_runner_and_bank_guard(self):
        s=runner([(0x10000,1,False,6)],HELPER+0x200000,strict=True)
        self.assertIn('move.l #0xcafe0000,%d7',s)
        self.assertIn('cmp.l 0x10f020,%d7',s)
        self.assertIn('cmpa.l 0x10f024,%a6',s)
        self.assertEqual(s.count('cmpi.w #0xb007,0x201000'),2)
        self.assertIn('cmp.l %d5,%d3',s)
        self.assertIn('fail_preserved:',s)

    def test_cpu_qualifier_rejects_mismatch(self):
        m={'negative':False,'case_counts':[1,1,2]}
        r={'magic':PASS,'failure':0,'group':3,'completed':4,'group_counts':[1,1,2]+[0]*13}
        qualify(m,r)
        with self.assertRaises(ValueError):qualify(m,dict(r,failure=6))
        with self.assertRaises(ValueError):qualify(m,dict(r,completed=3))
        m['negative']=True
        qualify(m,{'magic':FAIL,'failure':2,'group':2,'completed':1,'group_counts':[1]+[0]*15})
        with self.assertRaises(ValueError):qualify(m,r)

    def test_compare_gate_for_size_and_slowdown(self):
        def fake(profile,name,search):
            cycles={'idle_no_event':100,'missing_high':200,'last_key':300,'first_key':100,'invalid_elapsed':100}
            if search=='binary':cycles={k:v-10 for k,v in cycles.items()}
            return {'profile':profile,'manifest':{'workload':name,'search':search,'banked':False,
                'negative':False,'data_bytes':400,'total_bytes':600 if search=='linear' else 634},
                'cpu_result':{'cycle_samples':[{'kind':k,'first_case_cycles':v} for k,v in cycles.items()]}}
        rs=[fake(p,n,s) for p in ('aes:unibios40','neogeo:euro') for n in ('normal','maximum') for s in ('linear','binary')]
        self.assertEqual(len(comparison(rs)),4)
        rs[1]['cpu_result']['cycle_samples'][0]['first_case_cycles']=101
        with self.assertRaisesRegex(ValueError,'no-event regression'):comparison(rs)

if __name__=='__main__':unittest.main()

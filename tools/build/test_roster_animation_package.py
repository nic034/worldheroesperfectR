"""ROM-free structural tests for banked joint animation preflight."""
import sys
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'mame'))
from roster_animation_package_bench import attach_animation
from roster_extension_package_bench import build_inputs, _program, EVIDENCE_SHA
from roster_extension_package import (prepare_package, Grant, AnimationPlacement,
                                      common_animation_grants, pack_animation_addresses, guarded_animation_assembly)
from roster_animation_codec import encode_searchable
from roster_capacity_gate import Span, COMBAT_WINDOWS


class JointAnimationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.compiler=patch('roster_extension_package.assemble_decoder',return_value=b'\x4e\x75')
        cls.compiler.start()
        cls.inputs=attach_animation(build_inputs(_program(),'unused-by-pure-tests'))

    @classmethod
    def tearDownClass(cls):
        cls.compiler.stop()

    def plan(self,**changes):
        return prepare_package(**dict(self.inputs,**changes))

    def test_all_banks_bound_locked_and_deterministic(self):
        p=self.plan();vm=p.report['animation_vm']
        self.assertEqual(self.plan().report['animation_vm'],vm)
        self.assertFalse(p.report['activation_allowed'])
        self.assertFalse(vm['native_dispatch_verified'])
        self.assertEqual((vm['guard_fighter_id'],vm['guard_register']),(20,'D7.L'))
        self.assertEqual(vm['global_attack_ids'],list(range(0xa00,0xa08)))
        blocks=[b for b in p.payloads if b.purpose=='animation']
        self.assertEqual(len(blocks),30)
        for n in COMBAT_WINDOWS:
            local=[b for b in blocks if b.span.region==f'bank{n}']
            self.assertEqual(sum(len(b.data) for b in local),vm['bytes_per_bank'])
            self.assertEqual([(b.span.start,b.data) for b in local],
                             [(b.span.start,b.data) for b in blocks[:5]])

    def test_guard_rejects_full_word_alias_before_vm(self):
        p=encode_searchable(self.inputs['animation'].animation,indexed=True)
        s=guarded_animation_assembly(p,0x280000,0x281000,0x282000,0x283000)
        self.assertIn('_start:\ncmpi.l #20,%d7\nbeq.s qualified_animation_tick\nmoveq #-1,%d4\nrts\nqualified_animation_tick:',s)
        self.assertLess(s.index('cmpi.l #20,%d7'),s.index('cmpi.w #13,%d0'))

    def test_missing_pose_and_body_binding(self):
        a=self.inputs['animation']
        with self.assertRaisesRegex(ValueError,'pose IDs'):
            self.plan(animation=replace(a,pose_frames=('missing',*a.pose_frames[1:])))
        with self.assertRaisesRegex(ValueError,'body record'):
            self.plan(animation=replace(a,body_names=('missing',a.body_names[1])))
        aux=tuple(p for p in self.inputs['auxiliary']
                  if (p.span.name,p.span.region)!=('body-marker-0','bank6'))
        with self.assertRaisesRegex(ValueError,'six bank bindings'):
            self.plan(auxiliary=aux)

    def test_no_shared_grant_and_capacity_insufficient(self):
        grants=tuple(g for g in self.inputs['grants']
                     if not (g.purpose=='animation' and g.span.region=='bank6'))
        with self.assertRaisesRegex(ValueError,'do not fit'):
            self.plan(grants=grants)
        # One region individually contains space, but not at a shared address.
        grants=tuple(replace(g,span=replace(g.span,start=g.span.start+0x10000,end=g.span.end+0x10000))
                     if g.purpose=='animation' and g.span.region=='bank6' else g
                     for g in self.inputs['grants'])
        with self.assertRaisesRegex(ValueError,'do not fit'):
            self.plan(grants=grants)

    def test_explicit_placement_no_overlap_and_purpose(self):
        a=self.inputs['animation']
        bad=AnimationPlacement(0x280000,0x280000,0x281000,0x282000,0x281080)
        with self.assertRaises(ValueError):
            self.plan(animation=replace(a,placement=bad))
        bad=AnimationPlacement(0x90000,0x280080,0x281000,0x282000,0x280100)
        with self.assertRaisesRegex(ValueError,'combat bank'):
            self.plan(animation=replace(a,placement=bad))
        bad=AnimationPlacement(0x250000,0x280080,0x281000,0x282000,0x280100)
        with self.assertRaisesRegex(ValueError,'purpose-matched grant'):
            self.plan(animation=replace(a,placement=bad))

    def test_no_command_alias_and_zero_byte_block(self):
        base=dict(self.inputs)
        base['grants']=tuple(g for g in base['grants'] if g.purpose not in ('animation','body_collision_data'))
        base.pop('animation');base.pop('auxiliary')
        p=prepare_package(**attach_animation(base,commands=False))
        vm=p.report['animation_vm'];self.assertEqual(vm['command_count'],0)
        self.assertEqual(vm['placement']['animation-directory'],vm['placement']['animation-commands'])
        self.assertFalse(any(b.span.name=='animation-commands' for b in p.payloads))
        self.assertFalse(p.report['activation_allowed'])

    def test_adjacent_grants_not_joined(self):
        g=[]
        for n in COMBAT_WINDOWS:
            for i,begin in enumerate((0x280000,0x280004)):
                g.append(Grant(Span(f'bank{n}',begin,begin+4,f'g{i}'),
                               'animation','a'*64,EVIDENCE_SHA))
        self.assertEqual(common_animation_grants(g),[(0x280000,0x280004),(0x280004,0x280008)])
        with self.assertRaisesRegex(ValueError,'do not fit'):
            pack_animation_addresses((6,0,2,2,2),common_animation_grants(g))

    def test_exact_packing_boundaries(self):
        p=pack_animation_addresses((4,2,4,2,6),
                                   [(0x280000,0x280008),(0x281000,0x28100a)])
        self.assertEqual(len(set(p.addresses())),5)
        with self.assertRaisesRegex(ValueError,'do not fit'):
            pack_animation_addresses((4,2,4,2,8),
                                     [(0x280000,0x280008),(0x281000,0x28100a)])
        with self.assertRaisesRegex(ValueError,'invalid common'):
            pack_animation_addresses((4,2,4,2,6),
                                     [(0x280000,0x280008),(0x280006,0x280010)])


if __name__=='__main__':unittest.main()

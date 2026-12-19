import sys
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'mame'))
from roster_extension_package import prepare_package, Grant, AUXILIARY, block, sha
from roster_extension_package_bench import build_inputs, _program, EVIDENCE_SHA
from roster_capacity_gate import Span
from fighter_contract import ScriptPayload


class PackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Pure source tests cover structural rejection with a deliberately
        # tiny original RTS placeholder. The MAME bench separately assembles
        # the real decoder and executes it against the complete package.
        cls.compiler=patch('roster_extension_package.assemble_decoder',return_value=b'\x4e\x75')
        cls.compiler.start()
        cls.inputs=build_inputs(_program(),'unused-by-pure-tests')

    @classmethod
    def tearDownClass(cls):
        cls.compiler.stop()

    def plan(self,**changes):
        return prepare_package(**dict(self.inputs,**changes))

    def test_complete_known_components_and_locked_gate(self):
        p=self.plan()
        self.assertEqual(p.report['state_codec']['distinct_descriptors'],128)
        self.assertEqual(p.report['script_payload_count'],112)
        self.assertEqual(p.report['sprite_report']['distinct_tiles'],2)
        self.assertEqual(p.report['combat_selectors'],[0,2,3,4,5,6])
        self.assertEqual(p.report['missing_auxiliary_payload_categories'],AUXILIARY)
        self.assertEqual(p.report['unused_reserved_bytes'],0)
        self.assertEqual(len(p.report['payload_manifest']),len(p.payloads))
        for record,payload in zip(p.report['payload_manifest'],p.payloads):
            self.assertEqual(record['payload_sha256'],sha(payload.data))
        self.assertEqual(p.report['total_payload_bytes'],sum(len(b.data) for b in p.payloads))
        self.assertFalse(p.report['activation_allowed'])
        self.assertFalse(p.report['ownership_verified'])
        self.assertFalse(p.report['rom_written'])

    def test_missing_and_duplicate_banks(self):
        combat=self.inputs['combat']
        for c in (combat[:-1],combat[:-1]+(combat[0],)):
            with self.assertRaisesRegex(ValueError,'exactly six'):
                self.plan(combat=c)
        moved=replace(combat[0],collision_address=combat[0].collision_address+512)
        with self.assertRaisesRegex(ValueError,'page bases differ'):
            self.plan(combat=(moved,*combat[1:]))

    def test_missing_script_replica(self):
        with self.assertRaisesRegex(ValueError,'missing script'):
            self.plan(scripts=self.inputs['scripts'][:-1])

    def test_collision_pointer_middle_and_extra_record(self):
        c=self.inputs['combat']; b=c[0]
        bad=replace(b,collision_pointers=(b.collision_pointers[0]+2,*b.collision_pointers[1:]))
        with self.assertRaisesRegex(ValueError,'owned record entry'):
            self.plan(combat=(bad,*c[1:]))
        bad=replace(b,collision_records=(*b.collision_records,(0x269000,b'\0\0')))
        with self.assertRaisesRegex(ValueError,'unreferenced collision'):
            self.plan(combat=(bad,*c[1:]))

    def test_incomplete_attack_row_and_attack_count(self):
        c=self.inputs['combat']; b=c[0]
        bad=replace(b,attack_rows=(b.attack_rows[0][:-2],*b.attack_rows[1:]))
        with self.assertRaisesRegex(ValueError,'attack row size'):
            self.plan(combat=(bad,*c[1:]))
        bad=replace(b,attack_addresses=b.attack_addresses[:-1])
        with self.assertRaisesRegex(ValueError,'attack row'):
            self.plan(combat=(bad,*c[1:]))

    def test_stale_grant_fingerprint(self):
        grants=self.inputs['grants']
        bad=replace(grants[0],source_sha256='0'*64)
        with self.assertRaisesRegex(ValueError,'fingerprint mismatch'):
            self.plan(grants=(bad,*grants[1:]))

    def test_cross_purpose_grant_not_borrowed(self):
        grants=self.inputs['grants']
        # The same bytes appear reserved, but only for a different purpose.
        bad=replace(grants[0],purpose='palette_assets')
        with self.assertRaisesRegex(ValueError,'purpose-matched grant'):
            self.plan(grants=(bad,*grants[1:]))

    def test_cross_component_overlap(self):
        grants=self.inputs['grants']
        g=grants[0]
        overlap=Grant(g.span,'palette_assets',g.source_sha256,g.evidence_sha256)
        with self.assertRaisesRegex(ValueError,'overlapping ownership grants'):
            self.plan(grants=(*grants,overlap))

    def test_decoder_moves_into_script_even_with_broad_grant(self):
        p=replace(self.inputs['placement'],decoder_origin=0xb0000)
        # Existing script grant must not implicitly permit an executable block.
        with self.assertRaisesRegex(ValueError,'purpose-matched grant'):
            self.plan(placement=p)

    def test_sprite_bad_tile_id_and_wrong_source(self):
        with self.assertRaises(ValueError):
            self.plan(physical_tiles=(5,0x40000))
        with self.assertRaisesRegex(ValueError,'capacity mismatch'):
            self.plan(c32_sprites=b'\0'*128)
        tg=self.inputs['tile_reservations']
        bad=replace(tg[0],c32_region_sha256='0'*64)
        with self.assertRaisesRegex(ValueError,'fingerprint mismatch'):
            self.plan(tile_reservations=(bad,))

    def test_protected_fixed_area_not_available_even_with_grant(self):
        p=replace(self.inputs['placement'],decoder_origin=0x1000)
        grants=tuple(Grant(Span('fixed',0x1000,0x1002,'decoder'),'state',
                           g.source_sha256,g.evidence_sha256) if g.span.name=='decoder'
                     else g for g in self.inputs['grants'])
        with self.assertRaisesRegex(ValueError,'protected region'):
            self.plan(placement=p,grants=grants)

    def test_auxiliary_reservation_accounted_without_activation(self):
        src=self.inputs['sources']; grants=self.inputs['grants']
        payload=block('palette','palette_assets','fixed',0xc0000,b'\0\0\0\0')
        extra=Grant(Span('fixed',0xc0000,0xc0010,'palette-grant'),'palette_assets',
                    sha(src['fixed']),EVIDENCE_SHA)
        plan=self.plan(auxiliary=(payload,),grants=(*grants,extra))
        self.assertNotIn('palette_assets',plan.report['missing_auxiliary_payload_categories'])
        self.assertIn('palette_assets',plan.report['unqualified_auxiliary_categories'])
        self.assertEqual(plan.report['unused_reserved_bytes'],12)
        self.assertFalse(plan.report['activation_allowed'])


if __name__=='__main__':unittest.main()

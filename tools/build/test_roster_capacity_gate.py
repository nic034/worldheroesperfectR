import tempfile
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET

from roster_capacity_gate import (
    ALIGNMENT, BANK_MINIMUM, C32_END, COMBAT_WINDOWS, FIXED_MINIMUM, ROOT,
    Span, can_pack, catalog_layout, known_protected_spans, physical_program_span,
    screening, validate_placement,
)


class GateTest(unittest.TestCase):
    def check_reject(self, blocks, grants):
        with self.assertRaises(ValueError):
            validate_placement(blocks, grants)

    def test_exact_end_and_one_byte_over(self):
        # Synthetic grants only, not claims about commercial ROM ownership.
        exact = Span('samples', 0x7fff00, 0x800000, 'sample')
        self.assertTrue(validate_placement([exact], [exact]))
        over = Span('samples', exact.start, exact.end + 1, exact.name)
        self.check_reject([over], [over])

    def test_empty_and_unowned(self):
        s = Span('m1', 0, 1, 'byte')
        self.check_reject([], [s])
        self.check_reject([s], [])
        self.check_reject([s], [Span('m1', 1, 2, 'other')])

    def test_cannot_join_separate_grants(self):
        self.check_reject([Span('m1', 0, 4, 'block')],
                          [Span('m1', 0, 2, 'a'), Span('m1', 2, 4, 'b')])

    def test_overlap_and_adjacent(self):
        grant = Span('m1', 1, 8, 'grant')
        a, b = Span('m1', 1, 4, 'a'), Span('m1', 4, 8, 'b')
        self.assertTrue(validate_placement([a,b], [grant]))
        self.check_reject([a, Span('m1', 3, 8, 'b')], [grant])
        self.check_reject([a, Span('m1', 4, 8, 'a')], [grant])

    def test_bad_values_and_alignment(self):
        for s in [Span('fixed', True, 4, 'bool'), Span('fixed', 0x90001, 0x90004, 'odd'),
                  Span('m1', 3, 3, 'empty'), Span('bad', 0, 1, 'bad'),
                  Span('m1', 0, 1, '')]:
            self.check_reject([s], [s])

    def test_replicated_banks(self):
        rows = [Span(f'bank{n}', 0x220000, 0x220200, 'row') for n in COMBAT_WINDOWS]
        self.assertTrue(validate_placement(rows, rows))
        self.check_reject(rows[:-1], rows)
        moved = rows[:-1] + [Span(rows[-1].region, 0x220002, 0x220202, 'row')]
        self.check_reject(moved, moved)
        rogue = Span('bank1', 0x220000, 0x220200, 'row')
        self.check_reject([rogue], [rogue])

    def test_physical_mapping(self):
        expected = {'fixed': 0, **{f'bank{n}': (n+1)*0x100000 for n in COMBAT_WINDOWS}}
        for region, offset in expected.items():
            start = 0 if region == 'fixed' else 0x200000
            self.assertEqual(physical_program_span(Span(region,start,start+2,'test')),
                             (offset,offset+2))
        end = Span('bank6', 0x2ffffe, 0x300000, 'end')
        self.assertEqual(physical_program_span(end), (0x7ffffe,0x800000))
        self.check_reject([end], [end])  # register tail protected

    def test_builtin_protection_cannot_be_omitted(self):
        for blocked in known_protected_spans():
            self.check_reject([blocked], [blocked])
        s = Span('sprites', C32_END, C32_END+128, 'beyond')
        self.check_reject([s], [s])
        s = Span('sprites', 128, 255, 'partial tile')
        self.check_reject([s], [s])

    def test_packing_is_not_sum(self):
        self.assertFalse(can_pack([384,512], [448,448]))
        self.assertTrue(can_pack([384,512], [512,384]))
        self.assertFalse(can_pack([512,512], [1022]))
        self.assertTrue(can_pack([512,512], [1024]))
        self.assertTrue(can_pack(BANK_MINIMUM, [688]*21))
        self.assertFalse(can_pack(FIXED_MINIMUM, [246]*12))
        with self.assertRaises(ValueError):
            can_pack([True], [4])

    def test_pinned_screen(self):
        x = screening(ROOT/'patches/neogeo.xml')
        self.assertFalse(x['activation_allowed'])
        self.assertFalse(x['rom_written'])
        self.assertEqual(x['fixed']['known_minimum_bytes'], 2062)
        self.assertEqual(x['combat_banks']['known_minimum_per_window_bytes'], 2752)
        self.assertEqual(x['combat_banks']['minimum_all_windows_bytes'], 16512)
        self.assertFalse(x['fixed']['pack_in_reported_subset'])
        self.assertTrue(x['fixed']['all_reported_class_sized_runs_blocked'])
        self.assertTrue(x['combat_banks']['pack_in_reported_subset'])
        self.assertEqual(x['sprites_c32']['candidate_bytes'], 89472)
        self.assertTrue(all(x[k]['confirmed_owned_bytes'] == 0
                            for k in ('fixed','combat_banks','sprites_c32')))


class CatalogTest(unittest.TestCase):
    def layout(self, root):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)/'test.xml'
            ET.ElementTree(root).write(p)
            return catalog_layout(p)

    def fixture(self):
        root = ET.Element('softwarelist')
        part = ET.SubElement(ET.SubElement(root,'software',name='whpdm'),'part',interface='neo_cart')
        for n in ('maincpu','fixed','audiocpu','ymsnd:adpcma','sprites'):
            area = ET.SubElement(part,'dataarea',name=n,size='0x10')
            if n != 'sprites':
                ET.SubElement(area,'rom',name='synthetic',offset='0',size='16')
        return root, area

    def add_lane(self, area, start, size, flag='load16_byte'):
        ET.SubElement(area,'rom',name='synthetic',offset=str(start),size=str(size),loadflag=flag)

    def test_interleaving_and_exact_fit(self):
        root, area = self.fixture()
        self.add_lane(area,0,8)
        self.add_lane(area,1,8)
        self.assertEqual(self.layout(root)['regions']['sprites']['mapped_bytes'],16)

    def test_lane_overflow(self):
        root, area = self.fixture()
        self.add_lane(area,1,9)
        with self.assertRaisesRegex(ValueError,'exceeds'):
            self.layout(root)

    def test_same_lane_overlap(self):
        root, area = self.fixture()
        self.add_lane(area,0,6)
        self.add_lane(area,4,4)
        with self.assertRaisesRegex(ValueError,'overlapping'):
            self.layout(root)

    def test_linear_intersects_lane(self):
        root, area = self.fixture()
        self.add_lane(area,1,8)
        self.add_lane(area,0,2,'')
        with self.assertRaisesRegex(ValueError,'overlapping'):
            self.layout(root)

    def test_continue_stride_and_holes(self):
        root, area = self.fixture()
        self.add_lane(area,0,2)
        self.add_lane(area,8,2,'continue')
        self.assertEqual(self.layout(root)['regions']['sprites']['mapped_bytes'],4)
        self.add_lane(area,8,2,'continue')
        with self.assertRaises(ValueError):
            self.layout(root)

    def test_invalid_load_flag_and_orphan_continue(self):
        for flag in ('reload','continue','load16_word_swap'):
            root, area = self.fixture()
            self.add_lane(area,1,2,flag)
            with self.assertRaises(ValueError):
                self.layout(root)


if __name__ == '__main__':
    unittest.main()

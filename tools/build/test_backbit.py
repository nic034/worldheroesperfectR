#!/usr/bin/env python3
"""Verify the flash cartridge exports without using a game ROM."""
import runpy
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile


PATCHER = Path(__file__).resolve().parents[2] / 'patches' / 'WHPR_Patcher.py'
API = runpy.run_path(str(PATCHER))
M = API['M']
PAGE = API['BACKBIT_PAGE']


class FlashCartridgeExportTests(unittest.TestCase):
    def setUp(self):
        self.banks = [
            b''.join(bytes((bank, page)) * (PAGE // 2) for page in range(1, 9))
            for bank in range(9)
        ]
        self.banks[1] = self.banks[1][:PAGE] + b'\xff' * (7 * PAGE)
        self.banks[8] = self.banks[8][:-PAGE] + bytes(PAGE)

    def test_fixed_window_and_all_eight_selectors(self):
        packed = API['backbit_program_banks'](b''.join(self.banks))
        sizes = [M, PAGE, M, M, M, M, M, M, 7 * PAGE]
        self.assertEqual(list(map(len, packed)), sizes)
        self.assertEqual(sum(sizes), 8 * M)
        self.assertEqual(packed[0], self.banks[0])
        for selector in range(8):
            with self.subTest(selector=selector):
                bank = selector + 1
                self.assertEqual(packed[bank], self.banks[bank][:sizes[bank]])

    def test_one_nonuniform_byte_prevents_trimming(self):
        self.banks[8] = self.banks[8][:-1] + b'\xff'
        with self.assertRaisesRegex(ValueError, 'after NeoDecode packing'):
            API['backbit_program_banks'](b''.join(self.banks))

    def test_archive_has_numbered_program_banks_and_intact_chips(self):
        ordered = [['whpr-p1.p1', 'whpr-p2.p2'], ['whpr-s1.s1'], ['whpr-m1.m1'],
                   ['whpr-v1.v1'], ['whpr-c1.c1', 'whpr-c2.c2']]
        chips = {name: name.encode() for region in ordered[1:] for name in region}
        result = dict(chips, **{
            'whpr-p1.p1': b''.join(self.banks[:2]),
            'whpr-p2.p2': b''.join(self.banks[2:]),
        })
        expected = API['backbit_program_banks'](b''.join(self.banks))
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'WHPR_BackBit.zip'
            API['make_backbit'](path, result, ordered)
            with ZipFile(path) as archive:
                bank_names = [f'whpr.pd{i}' for i in range(1, 10)]
                self.assertEqual(archive.namelist(), bank_names + list(chips))
                for name, data in zip(bank_names, expected):
                    self.assertEqual(archive.read(name), data)
                for name, data in chips.items():
                    self.assertEqual(archive.read(name), data)

    def test_compact_archive_preserves_program_order_and_sprite_lanes(self):
        fixed_and_banks = [bytes((index, index + 10)) * (M // 2) for index in range(8)]
        ordered = [['p1', 'p2'], ['s1'], ['m1'], ['v1', 'v2'], ['c1', 'c2', 'c3', 'c4']]
        result = {name: name.encode() for region in ordered[1:] for name in region}
        result['p1'] = b''.join(fixed_and_banks[:2])
        result['p2'] = b''.join(fixed_and_banks[2:])
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'WHPR_BackBit.zip'
            API['make_backbit'](path, result, ordered)
            with ZipFile(path) as archive:
                self.assertEqual(set(archive.namelist()), {
                    'whpr.pd', 'whpr.sd', 'whpr.md', 'whpr.va', 'whpr.cl', 'whpr.ch',
                })
                self.assertEqual(archive.read('whpr.pd'), b''.join(fixed_and_banks))
                self.assertEqual(archive.read('whpr.sd'), b's1')
                self.assertEqual(archive.read('whpr.md'), b'm1')
                self.assertEqual(archive.read('whpr.va'), b'v1v2')
                self.assertEqual(archive.read('whpr.cl'), b'c1c3')
                self.assertEqual(archive.read('whpr.ch'), b'c2c4')

    def test_darksoft_interleaves_words_and_enables_full_sprite_address(self):
        ordered = [['p1', 'p2'], ['s1'], ['m1'], ['v1', 'v2'], ['c1', 'c2', 'c3', 'c4']]
        data = {'p1': b'\x11' * (2 * M), 'p2': b'\x22' * (6 * M), 's1': b's1', 'm1': b'm1',
                'v1': b'v1', 'v2': b'v2', 'c1': b'abcd', 'c2': b'ABCD', 'c3': b'efgh', 'c4': b'EFGH'}
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'WHPR_Darksoft.zip'
            API['make_darksoft'](path, data, ordered)
            with ZipFile(path) as archive:
                self.assertEqual(set(archive.namelist()), {
                    'whpr/prom', 'whpr/fpga', 'whpr/srom', 'whpr/m1rom', 'whpr/vroma0', 'whpr/crom0',
                })
                self.assertEqual(archive.read('whpr/prom'), data['p1'] + data['p2'])
                self.assertEqual(archive.read('whpr/srom'), b's1')
                self.assertEqual(archive.read('whpr/m1rom'), b'm1')
                self.assertEqual(archive.read('whpr/vroma0'), b'v1v2')
                self.assertEqual(archive.read('whpr/crom0'), b'abABcdCDefEFghGH')
                self.assertEqual(archive.read('whpr/fpga'), b'10')
            data['p2'] += b'\x33' * M
            previous = Path(work) / 'previous.zip'
            with self.assertRaisesRegex(ValueError, 'compact 8 MiB'):
                API['make_darksoft'](previous, data, ordered)
            self.assertFalse(previous.exists())


if __name__ == '__main__':
    unittest.main()

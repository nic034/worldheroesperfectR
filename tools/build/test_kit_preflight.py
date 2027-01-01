#!/usr/bin/env python3
"""ROM-free release-kit integrity tests; never reconstruct a game."""
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'patches'))
import WHPR_Patcher as patcher


class KitPreflight(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ZipFile(patcher.PACK) as kit:
            cls.entries = {n: kit.read(n) for n in kit.namelist()}

    def check_modified(self, change, error):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'WHPR_IPS.zip'
            files=self.entries.copy()
            change(files)
            with ZipFile(p,'w',ZIP_DEFLATED) as kit:
                for n,b in files.items():kit.writestr(n,b)
            with self.assertRaisesRegex(ValueError,error):patcher.check_kit(p,report=lambda _:None)

    def test_published_kit(self):
        log=[]
        self.assertEqual(patcher.check_kit(report=log.append),patcher.CURRENT_KIT_METADATA)
        self.assertIn('no ROM built',log[-1])

    def test_corrupted_final_stage(self):
        self.check_modified(lambda f:f.update({'final.zip':f['final.zip']+b'x'}),'bundle integrity failure')

    def test_rehashed_unpublished_stage(self):
        def modify(f):
            f['final.zip']+=b'x'
            m=json.loads(f['release.json'])
            m['final_sha256']=hashlib.sha256(f['final.zip']).hexdigest()
            f['release.json']=json.dumps(m).encode()
        self.check_modified(modify,'Not the current published game payload')

    def test_corrupted_c32_overlay(self):
        self.check_modified(lambda f:f.update({patcher.NEOSD_PATCH:f[patcher.NEOSD_PATCH]+b'x'}),'C32 overlay checksum mismatch')

    def test_wrong_expected_c32(self):
        def modify(f):
            m=json.loads(f['release.json']);m['neosd_c32']['neo_sha256']='0'*64
            f['release.json']=json.dumps(m).encode()
        self.check_modified(modify,'Not the current published game payload')

    def test_mismatched_script(self):
        self.check_modified(lambda f:f.update({'WHPR_Patcher.py':b'# obsolete\n'}),'Patcher/kit mismatch')

    def test_wrapper_xml_mismatch(self):
        self.check_modified(lambda f:f.update({'neogeo.xml':b'broken'}),'bundle XML mismatch')

    def test_unexpected_member(self):
        self.check_modified(lambda f:f.update({'experimental.ips':b'not published'}),'Unexpected current kit entries')


if __name__=='__main__':unittest.main()

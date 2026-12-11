#!/usr/bin/env python3
"""Verify both stock input paths without using cartridge dumps."""

import io
import json
import sys
import unittest
from pathlib import Path
from zipfile import ZipFile


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "patches"))
import WHPR_Patcher as patcher


def archive(entries):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as file:
        for name, data in entries.items():
            file.writestr(name, data)
    return ZipFile(buffer)


class StockVersions(unittest.TestCase):
    def setUp(self):
        names = sorted(patcher.WHP_VERSIONED_C_ROMS)
        names += [f"shared-{i}.rom" for i in range(24 - len(names))]
        self.version_a = {}
        self.version_b = {}
        self.patches = {}
        self.manifest = []
        for name in names:
            changed = name in patcher.WHP_VERSIONED_C_ROMS
            canonical = b"B" + name.encode()
            old = b"A" + name.encode() if changed else canonical
            self.version_a[name] = old
            self.version_b[name] = canonical
            size, crc, sha = patcher.identity(canonical)
            entry = {"cible": name, "source": name, "cible_taille": size,
                     "cible_crc32": crc, "cible_sha1": sha, "ips": None}
            if changed:
                delta = b"PATCH\x00\x00\x00\x00\x01BEOF"
                entry.update(source_crc32=patcher.identity(old)[1], ips=name + ".ips", ips_taille=len(delta))
                self.patches[entry["ips"]] = delta
            self.manifest.append(entry)

    def stock_stage(self, source, report=lambda message: None):
        entries = {"manifeste.json": json.dumps(self.manifest).encode(), **self.patches}
        with archive(source) as stock, archive(entries) as base:
            return patcher.stock_stage(stock, base, report=report)

    def test_both_versions_reach_the_same_verified_components(self):
        for label, source in [("A", self.version_a), ("B", self.version_b)]:
            with self.subTest(version=label):
                log = []
                self.assertEqual(self.stock_stage(source, log.append), self.version_b)
                self.assertEqual(log[-1], f"WHP source version {label} verified.")

    def test_rejects_mixed_sprite_roms(self):
        name = next(iter(patcher.WHP_VERSIONED_C_ROMS))
        mixed = {**self.version_b, name: self.version_a[name]}
        with self.assertRaisesRegex(ValueError, "Incomplete or unsupported WHP C-ROM set"):
            self.stock_stage(mixed)

    def test_version_b_checks_sha1_before_accepting_a_component(self):
        entry = self.manifest[0]
        self.assertIn(entry["cible"], patcher.WHP_VERSIONED_C_ROMS)
        entry["cible_sha1"] = "0" * 40
        with self.assertRaisesRegex(ValueError, "Size/CRC32/SHA-1 mismatch"):
            self.stock_stage(self.version_b)


if __name__ == "__main__":
    unittest.main()

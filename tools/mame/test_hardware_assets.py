#!/usr/bin/env python3
"""Test a closed MAME asset directory with original, tiny fixture archives."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
from zipfile import ZipFile

import hardware_assets as assets
from hardware_assets import check_assets, stage_assets


class StagedAssetsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.first = self.root / "first"
        self.second = self.root / "second"
        self.first.mkdir()
        self.second.mkdir()
        self.cart = self.root / "whprdiag.zip"
        self.archive(self.cart, b"original synthetic cartridge")
        self.archive(self.second / "aes.zip", b"original synthetic AES BIOS")
        self.archive(self.second / "neogeo.zip", b"original synthetic MVS BIOS")
        self.xml = self.root / "neogeo.xml"
        self.xml.write_text('<softwarelist name="neogeo"/>', encoding="utf-8")
        self.program = self.root / "program.bin"
        self.program.write_bytes(b"original diagnostic program")
        self.destination = self.root / "runtime"

    def archive(self, path, data):
        with ZipFile(path, "w") as archive:
            archive.writestr("diagnostic.bin", data)

    def stage(self, **overrides):
        options = dict(cartridge_zip=self.cart, software_list=self.xml, program=self.program,
                       bios_paths=[self.first, self.second], profiles=["aes:unibios40", "neogeo:euro"])
        options.update(overrides)
        return stage_assets(self.destination, **options)

    def test_returned_paths_are_closed_and_all_copies_match(self):
        staged = self.stage()
        self.assertEqual(check_assets(json.loads(json.dumps(staged))), [])
        self.assertEqual(staged["rompath"], str(self.destination / "roms"))
        self.assertNotIn(";", staged["rompath"])
        self.assertEqual(Path(staged["program"]).read_bytes(), self.program.read_bytes())
        self.assertEqual(Path(staged["zip"]).read_bytes(), self.cart.read_bytes())
        self.assertEqual((Path(staged["hashpath"]) / "neogeo.xml").read_bytes(), self.xml.read_bytes())
        self.assertTrue(any(entry["role"] == "manifest" for entry in staged["runtime_inputs"]))

    def test_first_existing_bios_archive_has_explicit_priority(self):
        self.archive(self.first / "aes.zip", b"first directory AES BIOS")
        staged = self.stage()
        self.assertEqual((Path(staged["rompath"]) / "aes.zip").read_bytes(), (self.first / "aes.zip").read_bytes())
        selected = next(entry for entry in staged["origin_inputs"] if entry["role"] == "bios:aes")
        self.assertEqual(selected["path"], str(self.first / "aes.zip"))

    def test_new_higher_priority_external_archive_cannot_change_runtime(self):
        staged = self.stage()
        original = (Path(staged["rompath"]) / "aes.zip").read_bytes()
        self.archive(self.first / "aes.zip", b"new higher priority external BIOS")
        self.assertEqual(check_assets(staged), [])
        self.assertEqual((Path(staged["rompath"]) / "aes.zip").read_bytes(), original)
        self.assertNotEqual(original, (self.first / "aes.zip").read_bytes())
        self.assertNotIn(str(self.first), staged["rompath"])
        self.assertNotIn(str(self.second), staged["rompath"])

    def test_unexpected_runtime_archive_is_rejected(self):
        staged = self.stage()
        self.archive(Path(staged["rompath"]) / "unexpected.zip", b"unexpected ROM source")
        changes = check_assets(staged)
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]["scope"], "inventory")
        self.assertEqual(changes[0]["status"], "unexpected")
        self.assertEqual(changes[0]["relative_path"], "roms/unexpected.zip")

    def test_unexpected_runtime_directory_is_rejected(self):
        staged = self.stage()
        (Path(staged["rompath"]) / "aes").mkdir()
        changes = check_assets(staged)
        self.assertTrue(any(c["scope"] == "inventory" and c["actual"] == "directory" for c in changes))

    def test_changed_origin_and_runtime_copy_are_reported_separately(self):
        staged = self.stage()
        self.program.write_bytes(b"changed external program")
        Path(staged["program"]).write_bytes(b"changed staged program")
        changes = check_assets(staged)
        self.assertEqual({(c["scope"], c["role"], c["status"]) for c in changes},
                         {("origin", "program", "changed"), ("runtime", "program", "changed")})

    def test_origin_change_while_staging_cannot_return_qualified_assets(self):
        copyfile = assets.shutil.copyfile

        def copy_then_change_origin(source, target):
            result = copyfile(source, target)
            if source == self.program:
                self.program.write_bytes(b"origin changed during staging")
            return result

        with mock.patch.object(assets.shutil, "copyfile", side_effect=copy_then_change_origin):
            with self.assertRaisesRegex(ValueError, "origins changed during staging"):
                self.stage()

    def test_copy_that_differs_from_unchanged_origin_is_rejected(self):
        copyfile = assets.shutil.copyfile

        def corrupt_program_copy(source, target):
            result = copyfile(source, target)
            if source == self.program:
                Path(target).write_bytes(b"incorrect staged program")
            return result

        with mock.patch.object(assets.shutil, "copyfile", side_effect=corrupt_program_copy):
            with self.assertRaisesRegex(ValueError, "Staged bytes differ"):
                self.stage()

    def test_missing_runtime_file_is_never_accepted(self):
        staged = self.stage()
        (Path(staged["rompath"]) / "aes.zip").unlink()
        changes = check_assets(staged)
        self.assertTrue(any(c["scope"] == "runtime" and c["status"] == "missing" for c in changes))
        self.assertTrue(any(c["scope"] == "inventory" and c["status"] == "missing" for c in changes))

    def test_manifest_modification_is_detected(self):
        staged = self.stage()
        Path(staged["manifest"]).write_text('{}\n', encoding="utf-8")
        changes = check_assets(staged)
        self.assertEqual([(c["role"], c["status"]) for c in changes], [("manifest", "changed")])

    def test_loose_or_7z_only_bios_layout_is_explicitly_rejected(self):
        (self.second / "aes.zip").unlink()
        (self.second / "aes.7z").write_bytes(b"unsupported 7z fixture")
        loose = self.second / "aes"
        loose.mkdir()
        (loose / "bios.rom").write_bytes(b"unsupported loose fixture")
        with self.assertRaisesRegex(ValueError, "loose BIOS files and 7z-only layouts are unsupported"):
            self.stage()

    def test_unreadable_zip_is_rejected(self):
        (self.second / "aes.zip").write_bytes(b"not a ZIP")
        with self.assertRaisesRegex(ValueError, "readable, nonempty ZIP"):
            self.stage()

    def test_existing_destination_is_rejected_without_overwrite(self):
        self.destination.mkdir()
        marker = self.destination / "keep.txt"
        marker.write_text("existing data", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            self.stage()
        self.assertEqual(marker.read_text(encoding="utf-8"), "existing data")

    def test_unrecognized_cartridge_filename_cannot_select_a_destination(self):
        bad = self.root / "unrelated.zip"
        self.archive(bad, b"unrelated cartridge")
        with self.assertRaisesRegex(ValueError, "whpdm.zip or whprdiag.zip"):
            self.stage(cartridge_zip=bad)


if __name__ == "__main__":
    unittest.main()

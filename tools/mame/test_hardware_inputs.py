#!/usr/bin/env python3
"""Regression tests for input identity across hardware-bench subprocesses.

Original runner reproduction: capture aes.zip's hash once, replace that file
during the first simulated MAME run, then accept the complete trace. The suite
reported PASS with a stale BIOS hash. These tests enforce fresh byte checks,
including same-size replacement with restored mtime; runner integration is
tested separately in test_hardware_bench.py. No commercial ROMs are used.
"""

import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import hardware_inputs as inputs


class InputIdentityTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.file = self.root / "aes.zip"
        self.file.write_bytes(b"original diagnostic BIOS fixture")

    def snapshot(self):
        return inputs.capture_inputs({"bios:aes": self.file})

    def symlink(self, path, target):
        try:
            path.symlink_to(target)
        except OSError as exc:
            self.skipTest("This environment cannot create filesystem symlinks: " + str(exc))

    def test_unchanged_input_round_trips_as_json(self):
        snapshot = json.loads(json.dumps(self.snapshot()))
        self.assertEqual(inputs.check_inputs(snapshot), [])
        self.assertEqual(snapshot[0]["role"], "bios:aes")
        self.assertEqual(snapshot[0]["path"], str(self.file.absolute()))
        self.assertEqual(snapshot[0]["size"], self.file.stat().st_size)
        self.assertEqual(snapshot[0]["sha256"], hashlib.sha256(self.file.read_bytes()).hexdigest())

    def test_same_size_and_restored_mtime_cannot_reuse_old_hash(self):
        snapshot = self.snapshot()
        previous = self.file.stat()
        original = self.file.read_bytes()
        self.file.write_bytes(bytes([original[0] ^ 1]) + original[1:])
        os.utime(self.file, ns=(previous.st_atime_ns, previous.st_mtime_ns))
        self.assertEqual(self.file.stat().st_size, previous.st_size)
        self.assertEqual(self.file.stat().st_mtime_ns, previous.st_mtime_ns)
        changes = inputs.check_inputs(snapshot)
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]["status"], "changed")
        self.assertEqual(changes[0]["fields"], ["sha256"])

    @staticmethod
    def stat_with_ctime(value, ctime):
        fields = {name: getattr(value, name) for name in (
            "st_mode", "st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")}
        return SimpleNamespace(**{**fields, "st_ctime_ns": ctime})

    def test_stable_windows_stat_and_fstat_ctime_difference_is_allowed(self):
        # CPython 3.12 Windows can report creation time through stat(path) and
        # metadata ChangeTime through fstat(fd). A stable file is still valid.
        fstat = os.fstat

        def descriptor_stat(fd):
            value = fstat(fd)
            return self.stat_with_ctime(value, value.st_ctime_ns + 1000000)

        with mock.patch.object(inputs.os, "fstat", side_effect=descriptor_stat):
            snapshot = self.snapshot()
            self.assertEqual(inputs.check_inputs(snapshot), [])
        self.assertEqual(snapshot[0]["sha256"], hashlib.sha256(self.file.read_bytes()).hexdigest())

    def test_descriptor_ctime_change_during_read_is_still_rejected(self):
        fstat, calls = os.fstat, 0

        def descriptor_stat(fd):
            nonlocal calls
            calls += 1
            value = fstat(fd)
            return self.stat_with_ctime(value, value.st_ctime_ns + (1000000 if calls > 1 else 0))

        with mock.patch.object(inputs.os, "fstat", side_effect=descriptor_stat):
            with self.assertRaisesRegex(OSError, "input changed while hashing"):
                self.snapshot()

    def test_path_ctime_change_during_read_is_still_rejected(self):
        path_stat, calls = Path.stat, 0

        def current_stat(path, *args, **kwargs):
            nonlocal calls
            value = path_stat(path, *args, **kwargs)
            if path == self.file:
                calls += 1
                if calls > 1:
                    return self.stat_with_ctime(value, value.st_ctime_ns + 1000000)
            return value

        with mock.patch.object(Path, "stat", new=current_stat):
            with self.assertRaisesRegex(OSError, "input changed while hashing"):
                self.snapshot()

    def test_atomic_replacement_before_first_open_is_rejected(self):
        replacement = self.root / "replacement.zip"
        replacement.write_bytes(self.file.read_bytes())
        previous = self.file.stat()
        os.utime(replacement, ns=(previous.st_atime_ns, previous.st_mtime_ns))
        path_open, replaced = Path.open, False

        def open_after_replacement(path, *args, **kwargs):
            nonlocal replaced
            if path == self.file and not replaced:
                replaced = True
                os.replace(replacement, self.file)
            return path_open(path, *args, **kwargs)

        with mock.patch.object(Path, "open", new=open_after_replacement):
            with self.assertRaisesRegex(OSError, "input changed while hashing"):
                self.snapshot()
        self.assertTrue(replaced)

    def test_reopened_path_must_refer_to_the_hashed_file(self):
        other = self.root / "other.zip"
        other.write_bytes(self.file.read_bytes())
        previous = self.file.stat()
        os.utime(other, ns=(previous.st_atime_ns, previous.st_mtime_ns))
        path_open, opens = Path.open, 0

        def replaced_open(path, *args, **kwargs):
            nonlocal opens
            if path == self.file:
                opens += 1
                if opens == 2:
                    return path_open(other, *args, **kwargs)
            return path_open(path, *args, **kwargs)

        # Keep path stats unchanged to ensure the reopened descriptor check,
        # rather than a path-metadata comparison, catches the replacement.
        with mock.patch.object(Path, "open", new=replaced_open):
            with self.assertRaisesRegex(OSError, "input changed while hashing"):
                self.snapshot()
        self.assertEqual(opens, 2)

    def test_size_change_is_recorded_with_new_hash(self):
        snapshot = self.snapshot()
        with self.file.open("ab") as stream:
            stream.write(b"extra")
        change, = inputs.check_inputs(snapshot)
        self.assertEqual(change["status"], "changed")
        self.assertEqual(change["fields"], ["size", "sha256"])

    def test_deleted_input_is_missing(self):
        snapshot = self.snapshot()
        self.file.unlink()
        change, = inputs.check_inputs(snapshot)
        self.assertEqual(change["status"], "missing")
        self.assertEqual(change["role"], "bios:aes")

    def test_directory_replacement_is_unreadable(self):
        snapshot = self.snapshot()
        self.file.unlink()
        self.file.mkdir()
        change, = inputs.check_inputs(snapshot)
        self.assertEqual(change["status"], "unreadable")

    def test_permission_error_is_not_treated_as_unchanged(self):
        snapshot = self.snapshot()
        # chmod is ineffective for a privileged test process; simulate the OS
        # read denial while leaving the real snapshot validation in place.
        with mock.patch.object(Path, "open", side_effect=PermissionError("read denied")):
            change, = inputs.check_inputs(snapshot)
        self.assertEqual(change["status"], "unreadable")
        self.assertIn("read denied", change["error"])

    def test_changed_symlink_target_is_visible_even_with_identical_bytes(self):
        other = self.root / "another-bios.zip"
        other.write_bytes(self.file.read_bytes())
        link = self.root / "selected-bios.zip"
        self.symlink(link, self.file)
        snapshot = inputs.capture_inputs({"bios:selected": link})
        link.unlink()
        self.symlink(link, other)
        change, = inputs.check_inputs(snapshot)
        self.assertEqual(change["status"], "changed")
        self.assertEqual(change["fields"], ["resolved_path"])
        self.assertEqual(change["path"], str(link.absolute()))

    def test_broken_symlink_is_missing(self):
        link = self.root / "selected-bios.zip"
        self.symlink(link, self.file)
        snapshot = inputs.capture_inputs({"bios:selected": link})
        self.file.unlink()
        change, = inputs.check_inputs(snapshot)
        self.assertEqual(change["status"], "missing")

    def test_symlink_loop_is_unreadable(self):
        link = self.root / "selected-bios.zip"
        self.symlink(link, self.file)
        snapshot = inputs.capture_inputs({"bios:selected": link})
        link.unlink()
        self.symlink(link, link)
        change, = inputs.check_inputs(snapshot)
        self.assertEqual(change["status"], "unreadable")

    def test_multiple_roles_are_preserved_and_only_mutation_is_reported(self):
        rom = self.root / "original-diagnostic.zip"
        rom.write_bytes(b"diagnostic ROM bytes")
        snapshot = inputs.capture_inputs({"rom": rom, "bios": self.file})
        rom.write_bytes(b"modified diagnostic ROM bytes")
        changes = inputs.check_inputs(snapshot)
        self.assertEqual([entry["role"] for entry in snapshot], ["bios", "rom"])
        self.assertEqual([change["role"] for change in changes], ["rom"])

    def test_multiblock_hash_is_complete(self):
        payload = b"a" * inputs.BLOCK_SIZE + b"b" * inputs.BLOCK_SIZE + b"last block"
        self.file.write_bytes(payload)
        entry, = self.snapshot()
        self.assertEqual(entry["sha256"], hashlib.sha256(payload).hexdigest())
        self.assertEqual(entry["size"], len(payload))

    def test_missing_initial_input_cannot_create_a_partial_snapshot(self):
        self.file.unlink()
        with self.assertRaises(FileNotFoundError):
            self.snapshot()

    def test_empty_or_malformed_snapshot_is_rejected(self):
        with self.assertRaises(ValueError):
            inputs.capture_inputs({})
        for snapshot in ([], [{}], [{"role": []}]):
            with self.subTest(snapshot=snapshot), self.assertRaises(ValueError):
                inputs.check_inputs(snapshot)
        snapshot = self.snapshot()
        snapshot.append(copy.deepcopy(snapshot[0]))
        with self.assertRaises(ValueError):
            inputs.check_inputs(snapshot)


if __name__ == "__main__":
    unittest.main()

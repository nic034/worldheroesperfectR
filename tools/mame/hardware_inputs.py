"""Capture and recheck the files that identify a hardware-bench execution.

Every check hashes the bytes again, even when size and timestamps are unchanged.
The configured path and resolved target are retained so changing a symlink is
visible even when both targets contain identical bytes. Reading uses bounded
blocks; ROM and emulator binaries are never loaded completely into memory.

Checks before and after a subprocess detect persistent input changes. They do
not prove that an input was never temporarily changed and restored between the
checks; immutable input copies are needed for that stronger guarantee.
"""

from collections.abc import Mapping
import errno
import hashlib
import os
from pathlib import Path
import re
import stat


IDENTITY_FIELDS = ("resolved_path", "size", "sha256")
BLOCK_SIZE = 1024 * 1024


def _stat_identity(value):
    # These are race checks, not a cache key. Identical metadata never avoids
    # hashing, and atime is excluded because reading may legitimately update it.
    # Compare values from the same API only: on Windows CPython 3.12, stat(path)
    # preserves birthtime in ctime while fstat(fd) can expose metadata ChangeTime.
    # See https://github.com/python/cpython/issues/157671.
    return (value.st_dev, value.st_ino, value.st_size,
            value.st_mtime_ns, value.st_ctime_ns)


def _read_identity(path):
    resolved = path.resolve(strict=True)
    before_path = path.stat()
    if not stat.S_ISREG(before_path.st_mode):
        raise OSError(errno.EINVAL, "input is not a regular file", str(path))
    digest, size = hashlib.sha256(), 0
    with path.open("rb") as source:
        opened = os.fstat(source.fileno())
        if not stat.S_ISREG(opened.st_mode):
            raise OSError(errno.EINVAL, "opened input is not a regular file", str(path))
        for block in iter(lambda: source.read(BLOCK_SIZE), b""):
            digest.update(block)
            size += len(block)
        after_read = os.fstat(source.fileno())
        # Reopen the configured path while the original descriptor is still
        # alive. Comparing fstat with fstat binds the bytes read to the current
        # path without assuming stat(path) reports identical timestamp fields.
        with path.open("rb") as current:
            reopened = os.fstat(current.fileno())
            after_path = path.stat()
            if (path.resolve(strict=True) != resolved or size != after_read.st_size
                    or _stat_identity(before_path) != _stat_identity(after_path)
                    or _stat_identity(opened) != _stat_identity(after_read)
                    or _stat_identity(after_read) != _stat_identity(reopened)):
                raise OSError(errno.EBUSY, "input changed while hashing", str(path))
    return {"resolved_path": str(resolved), "sha256": digest.hexdigest(), "size": size}


def capture_inputs(inputs):
    """Return JSON-serializable identities for a nonempty role-to-path mapping.

    Missing, unreadable, nonregular or concurrently replaced files raise an
    error. Callers must fail the qualification instead of dropping those inputs.
    """
    if not isinstance(inputs, Mapping) or not inputs:
        raise ValueError("capture_inputs requires a nonempty role-to-path mapping")
    if any(not isinstance(role, str) or not role for role in inputs):
        raise ValueError("input roles must be nonempty strings")
    snapshot = []
    for role, value in sorted(inputs.items()):
        # Preserve this path rather than resolving it here: future checks must
        # follow the same configured symlink, including a changed target.
        path = Path(value).expanduser().absolute()
        snapshot.append({"role": role, "path": str(path), **_read_identity(path)})
    return snapshot


def check_inputs(snapshot):
    """Return changed/missing/unreadable entries; an empty list means unchanged.

    Each change includes role, configured path, status and expected identity.
    Changed files also include their actual identity and the differing fields.
    Malformed snapshots raise ValueError rather than silently checking nothing.
    """
    if not isinstance(snapshot, list) or not snapshot:
        raise ValueError("check_inputs requires a nonempty captured snapshot")
    changes, roles = [], set()
    for entry in snapshot:
        if not isinstance(entry, dict):
            raise ValueError("input snapshot entry must be an object")
        role, path = entry.get("role"), entry.get("path")
        if not isinstance(role, str) or not role or role in roles:
            raise ValueError("input snapshot roles must be unique nonempty strings")
        roles.add(role)
        if (not isinstance(path, str) or not Path(path).is_absolute()
                or not isinstance(entry.get("resolved_path"), str)
                or not Path(entry["resolved_path"]).is_absolute()
                or type(entry.get("size")) is not int or entry["size"] < 0
                or not isinstance(entry.get("sha256"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])):
            raise ValueError("invalid captured identity for " + role)
        expected = {key: entry[key] for key in IDENTITY_FIELDS}
        change = {"role": role, "path": path, "expected": expected}
        try:
            actual = _read_identity(Path(path))
        except FileNotFoundError as exc:
            changes.append({**change, "status": "missing", "error": str(exc)})
        except (OSError, RuntimeError) as exc:
            # pathlib on older supported Python versions reports a symlink
            # loop as RuntimeError rather than OSError(ELOOP).
            changes.append({**change, "status": "unreadable", "error": str(exc)})
        else:
            fields = [key for key in IDENTITY_FIELDS if actual[key] != expected[key]]
            if fields:
                changes.append({**change, "status": "changed", "fields": fields, "actual": actual})
    return changes

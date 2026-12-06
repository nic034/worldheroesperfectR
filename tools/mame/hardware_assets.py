"""Stage a closed set of MAME assets and verify its identity and inventory.

The returned ROM/hash paths contain copies only. External search directories
are used once to select BIOS ZIPs and must never be passed to the subprocess.
Consequently, a newly added higher-priority external archive cannot silently
change the assets used by later repetitions. No BIOS or game bytes ship here.
"""

import json
import os
from pathlib import Path
import shutil
import stat
from zipfile import BadZipFile, ZipFile

from hardware_inputs import capture_inputs, check_inputs


CART_NAMES = {"whpdm.zip", "whprdiag.zip"}


def _absolute(path):
    return Path(path).expanduser().absolute()


def _require_zip(path):
    try:
        with ZipFile(path) as archive:
            if not archive.infolist():
                raise ValueError("empty ZIP")
    except (OSError, BadZipFile, ValueError) as exc:
        raise ValueError("A readable, nonempty ZIP is required: %s (%s)" % (path, exc)) from exc


def _inventory(root):
    if root.is_symlink() or not root.is_dir():
        raise OSError("Runtime asset root must be a real directory: " + str(root))
    entries = {}

    def unreadable(error):
        raise error

    for current, directories, files in os.walk(root, followlinks=False, onerror=unreadable):
        for name in sorted(directories + files):
            path = Path(current) / name
            mode = path.lstat().st_mode
            kind = ("symlink" if stat.S_ISLNK(mode) else "directory" if stat.S_ISDIR(mode)
                    else "file" if stat.S_ISREG(mode) else "special")
            entries[path.relative_to(root).as_posix()] = kind
    return dict(sorted(entries.items()))


def stage_assets(destination, *, cartridge_zip, software_list, program, bios_paths, profiles):
    """Copy the selected cartridge, BIOS ZIPs, XML and program into a new root.

    bios_paths is an ordered iterable of search directories. The first existing
    aes.zip/neogeo.zip is selected independently. A ZIP for each requested
    system is mandatory; loose BIOS files and 7z-only layouts are unsupported.
    Available ZIPs for both systems are copied, even for a single-system run.
    """
    destination = _absolute(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Runtime asset directory must be new: " + str(destination))
    cartridge_zip = _absolute(cartridge_zip)
    if cartridge_zip.name not in CART_NAMES:
        raise ValueError("Cartridge must be named whpdm.zip or whprdiag.zip")
    if isinstance(bios_paths, (str, bytes, os.PathLike)):
        raise ValueError("bios_paths must contain ordered directory paths")
    directories = [_absolute(path) for path in bios_paths]
    if isinstance(profiles, str):
        raise ValueError("profiles must be a sequence of MAME profiles")
    profiles = list(profiles)
    systems = {value.split(":", 1)[0] for value in profiles if isinstance(value, str)}
    if (not profiles or len(systems) == 0 or not systems <= {"aes", "neogeo"}
            or any(not isinstance(value, str) or ":" not in value for value in profiles)):
        raise ValueError("Profiles must identify AES or MVS BIOS configurations")

    origins = {"cartridge_zip": cartridge_zip, "software_list": _absolute(software_list),
               "program": _absolute(program)}
    relative = {"cartridge_zip": "roms/" + cartridge_zip.name,
                "software_list": "hash/neogeo.xml", "program": "program.bin"}
    for system in ("aes", "neogeo"):
        name = system + ".zip"
        chosen = next((directory / name for directory in directories if (directory / name).is_file()), None)
        if chosen is None:
            if system in systems:
                raise ValueError("Missing %s in BIOS paths; loose BIOS files and 7z-only layouts are unsupported" % name)
            continue
        origins["bios:" + system] = chosen
        relative["bios:" + system] = "roms/" + name
    for role, path in origins.items():
        if role == "cartridge_zip" or role.startswith("bios:"):
            _require_zip(path)
    origin_inputs = capture_inputs(origins)
    destination.mkdir(parents=True, exist_ok=False)
    (destination / "roms").mkdir()
    (destination / "hash").mkdir()
    targets = {role: destination / relative[role] for role in origins}
    for role, source in origins.items():
        shutil.copyfile(source, targets[role])
        if role == "cartridge_zip" or role.startswith("bios:"):
            _require_zip(targets[role])
    changes = check_inputs(origin_inputs)
    if changes:
        raise ValueError("Asset origins changed during staging: " + json.dumps(changes))
    copied_inputs = capture_inputs(targets)
    expected = {entry["role"]: entry for entry in origin_inputs}
    for copied in copied_inputs:
        original = expected[copied["role"]]
        if (copied["sha256"], copied["size"]) != (original["sha256"], original["size"]):
            raise ValueError("Staged bytes differ from captured origin: " + copied["role"])

    manifest = destination / "manifest.json"
    manifest.write_text(json.dumps({
        "schema": 1, "profiles": profiles,
        "scope": "Closed MAME asset paths; BIOS/game copies are local user inputs, not distributable project data.",
        "origin_inputs": origin_inputs, "copied_inputs": copied_inputs,
    }, indent=2) + "\n", encoding="utf-8")
    # The manifest cannot contain its own hash. Its identity is retained in the
    # returned snapshot, alongside all files that MAME and the observer read.
    runtime_inputs = capture_inputs({**targets, "manifest": manifest})
    return {"root": str(destination), "rompath": str(destination / "roms"),
            "hashpath": str(destination / "hash"), "program": str(targets["program"]),
            "zip": str(targets["cartridge_zip"]), "manifest": str(manifest),
            "origin_inputs": origin_inputs, "runtime_inputs": runtime_inputs,
            "expected_inventory": _inventory(destination)}


def check_assets(staged):
    """Check origins, copies and the closed runtime inventory without caching.

    Returned changes have a scope (origin/runtime/inventory), a role and status.
    Unexpected files, directories or links are rejected even when all expected
    files retain their original bytes.
    """
    changes = [{**change, "scope": "origin"} for change in check_inputs(staged["origin_inputs"])]
    changes += [{**change, "scope": "runtime"} for change in check_inputs(staged["runtime_inputs"])]
    root = Path(staged["root"])
    try:
        current = _inventory(root)
    except OSError as exc:
        changes.append({"scope": "inventory", "role": "runtime_root", "path": str(root),
                        "status": "unreadable", "error": str(exc)})
        return changes
    expected = staged["expected_inventory"]
    for relative in sorted(expected.keys() | current.keys()):
        before, after = expected.get(relative), current.get(relative)
        if before != after:
            changes.append({"scope": "inventory", "role": "runtime_inventory",
                            "path": str(root / relative), "relative_path": relative,
                            "status": "unexpected" if before is None else "missing" if after is None else "changed",
                            "expected": before, "actual": after})
    return changes

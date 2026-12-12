#!/usr/bin/env python3
"""Fail-closed hardware-contract bench for WHPR and its synthetic controls.

No MAME result is physical hardware certification. `selftest` executes original
diagnostic code, never WHPR. `run` requires the user's reconstructed whpdm set.
Every run has a fresh evidence directory, nonce and isolated MAME/NVRAM state.
"""

import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
import xml.etree.ElementTree as ET
from zipfile import ZipFile
from zlib import crc32

import test_modes
from hardware_inputs import capture_inputs, check_inputs
from hardware_assets import stage_assets, check_assets

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parents[1]
ERROR_CODES = {
    "BANK_PORT_ALIAS", "BANK_BYTE", "BANK_RANGE", "BANK_IRQ_ACTIVE",
    "BANK_WINDOW_MISMATCH", "FIXED_WINDOW_MISMATCH",
    "VRAM_BYTE", "VRAM_ADDRESS_MISMATCH", "VRAM_READBACK_MISMATCH", "WATCHDOG_GAP", "UNEXPECTED_RESET",
    "CPU_BUS_ERROR", "CPU_ADDRESS_ERROR", "CPU_ILLEGAL_INSTRUCTION", "CPU_DIVIDE_BY_ZERO",
    "CPU_CHK", "CPU_TRAPV", "CPU_PRIVILEGE_VIOLATION",
}
REVIEW_CODES = {"VRAM_MIRROR", "PALETTE_ACTIVE_ACCESS", "SPRITE_LIST_INDEX", "SPRITE_TILE_RANGE",
                "CPU_TRACE", "CPU_LINE_A", "CPU_LINE_F"}
EXCEPTION_CODES = {
    "CPU_BUS_ERROR": 2, "CPU_ADDRESS_ERROR": 3, "CPU_ILLEGAL_INSTRUCTION": 4,
    "CPU_DIVIDE_BY_ZERO": 5, "CPU_CHK": 6, "CPU_TRAPV": 7,
    "CPU_PRIVILEGE_VIOLATION": 8, "CPU_TRACE": 9, "CPU_LINE_A": 10, "CPU_LINE_F": 11,
}
INCOMPLETE_CODES = {"OBSERVER_ERROR", "TAP_GAP", "TRACE_OVERFLOW"}
KNOWN_CODES = ERROR_CODES | REVIEW_CODES | INCOMPLETE_CODES
BASE_COVERAGE = {"bank_writes": 1, "vram_writes": 1, "vram_data_writes": 1, "watchdog_kicks": 1,
                 "bank_window_samples": 1, "bank_window_resolved": 1, "bank_window_compared": 1,
                 "fixed_window_samples": 1}
CONTINUE_CASES = ("continue_solo", "continue_versus")
CONTINUE_CAPTURES = ("player-before-continue", "mode-before-continue", "continue-screen",
                     "player-after-continue", "mode-after-continue")
GAME_PROGRAM_CHIPS = (("whpr-p1.p1", 0x200000), ("whpr-p2.p2", 0x600000))
GAME_CASES = tuple(dict.fromkeys((
    *test_modes.SCENARIOS, test_modes.NORMAL_MATCH, *test_modes.STAGE_BANKS,
    *test_modes.TRAP_CASES, *test_modes.SERIES_CASES, *test_modes.MUSIC_CASES,
    *test_modes.BACKGROUND_CASES, *test_modes.TOSS_CASES, *CONTINUE_CASES,
)))
RUNTIME_ERROR = re.compile(
    r"\[LUA ERROR\]|HARDWARE_OBSERVER_ERROR|Error running autoboot script|Error in .*callback|Fatal error", re.I
)


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def source_hashes():
    return {p.name: sha256(p) for p in sorted(SCRIPTS.iterdir()) if p.suffix in {".lua", ".py"}}


def _integer(value):
    return type(value) is int and value >= 0


def _number(value):
    return type(value) in (int, float) and 0 <= value <= 1e12 and math.isfinite(value)


def _reject_constant(value):
    raise ValueError("non-finite JSON value: " + value)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def validate_exceptions(header, footer, events, counts, event_counts, errors):
    """Require both native counters and bounded details, including startup."""
    data = footer.get("cpu_exceptions")
    if (header.get("cpu_exceptions_enabled") is not True or not isinstance(data, dict)
            or data.get("enabled") is not True or data.get("healthy") is not True
            or data.get("closed") is not True or data.get("startup_closed") is not True
            or type(data.get("observer_errors")) is not int or data["observer_errors"] != 0
            or data.get("backend") != "mame-epset" or data.get("context_time") != "lua_collection"):
        errors.append("native exception observation is absent, incomplete or unhealthy")
        return
    mappings = [data.get(key) for key in ("native_counts", "startup_counts", "armed_counts", "detail_counts")]
    if any(not isinstance(value, dict) or set(value) != set(EXCEPTION_CODES)
           or any(not _integer(n) for n in value.values()) for value in mappings):
        errors.append("invalid native exception counters")
        return
    native, startup, armed, details = mappings
    observed_details = Counter(e["code"] for e in events if e["code"] in EXCEPTION_CODES)
    observed_startup = Counter(e["code"] for e in events if e["code"] in EXCEPTION_CODES
                              and e.get("observation_phase") == "startup")
    observed_armed = Counter(e["code"] for e in events if e["code"] in EXCEPTION_CODES
                            and e.get("observation_phase") == "armed")
    for code in EXCEPTION_CODES:
        if (native[code] != startup[code] + armed[code] or native[code] != event_counts.get(code, 0)
                or details[code] != min(native[code], 16) or details[code] != observed_details[code]
                or observed_startup[code] > startup[code] or observed_armed[code] > armed[code]):
            errors.append("native exception event/count mismatch: " + code)
    expected_counts = {
        "cpu_exceptions": sum(native.values()), "cpu_exceptions_startup": sum(startup.values()),
        "cpu_exceptions_armed": sum(armed.values()), "cpu_exception_details": sum(details.values()),
        "cpu_exception_details_suppressed": sum(native.values()) - sum(details.values()),
    }
    if any(counts.get(key) != value for key, value in expected_counts.items()):
        errors.append("native exception summary counters disagree")
    start, start_time = data.get("coverage_start_frame"), data.get("coverage_start_time")
    if (not _integer(start) or not _number(start_time) or not _integer(header.get("frame"))
            or start != header["frame"] or start_time != header.get("time")
            or data.get("arm_frame") != header.get("arm_frame")
            or data.get("last_poll_frame") != footer.get("frame")
            or data.get("last_poll_time") != footer.get("time")
            or data.get("detail_limit") != 16 or not _integer(footer.get("armed_frames"))
            or not _integer(counts.get("cpu_exception_polls"))
            or counts["cpu_exception_polls"] < footer.get("armed_frames", 0)):
        errors.append("native exception coverage does not match the recorded interval")


def validate_trace(path, *, session, case, profile, min_frames=120,
                   required=None, returncode=0, runtime_error=None, require_exceptions=True, sprite_tiles=None):
    """Recompute the verdict from complete evidence, never trust a PASS string.

INCOMPLETE means the observation cannot support a conclusion. NOT_OBSERVED
means the trace is complete but the required activity was not exercised.
REVIEW is reserved for indicators that are not established hardware failures.
"""
    result = {"status": "INCOMPLETE", "integrity_errors": [], "missing_coverage": [],
              "violations": [], "review": [], "event_counts": {}, "counts": {},
              "events": [], "trace": str(path)}
    errors = result["integrity_errors"]
    if returncode != 0:
        errors.append("MAME did not complete successfully: " + str(returncode))
    if runtime_error:
        errors.append(str(runtime_error))
    try:
        path = Path(path)
        if path.stat().st_size > 32 * 1024 * 1024:
            raise ValueError("trace exceeds 32 MiB")
        raw = path.read_text(encoding="utf-8")
        if not raw.endswith("\n"):
            raise ValueError("trace has no final newline")
        lines = raw.splitlines()
        if not 3 <= len(lines) <= 10002:
            raise ValueError("invalid trace length")
        rows = [json.loads(line, parse_constant=_reject_constant, object_pairs_hook=_unique_object) for line in lines]
        if any(not isinstance(row, dict) for row in rows):
            raise ValueError("trace row is not an object")
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        errors.append("unreadable/incomplete trace: " + str(exc))
        return result

    header, footer = rows[0], rows[-1]
    if header.get("kind") != "header" or type(header.get("schema")) is not int or header["schema"] != 2:
        errors.append("missing or unsupported header")
    if footer.get("kind") != "footer":
        errors.append("missing final footer")
    for key, expected in (("session", session), ("case", case), ("profile", profile)):
        if header.get(key) != expected:
            errors.append("wrong header " + key)
    if footer.get("session") != session:
        errors.append("wrong footer session")
    if header.get("system") != profile.split(":", 1)[0]:
        errors.append("wrong emulated system")
    if not isinstance(header.get("mame_version"), str) or not header["mame_version"]:
        errors.append("missing emulator version")
    if not _integer(header.get("arm_frame")):
        errors.append("invalid arm frame")

    previous_frame, previous_time = -1, -1.0
    arms, heartbeats, details = [], [], Counter()
    for index, row in enumerate(rows):
        if type(row.get("seq")) is not int or row["seq"] != index:
            errors.append("broken sequence at row " + str(index))
        kind = row.get("kind")
        if not isinstance(kind, str) or kind not in {"header", "arm", "event", "heartbeat", "footer"}:
            errors.append("unknown row kind at " + str(index))
        if kind == "header" and index != 0 or kind == "footer" and index != len(rows) - 1:
            errors.append("duplicate or misplaced header/footer")
        frame, time = row.get("frame"), row.get("time")
        if not _integer(frame) or not _number(time):
            errors.append("invalid frame/time at row " + str(index))
        else:
            if frame < previous_frame or time < previous_time:
                errors.append("frame/time moved backwards")
            previous_frame, previous_time = frame, time
        if kind == "arm":
            arms.append(row)
        elif kind == "heartbeat":
            heartbeats.append(row)
            if not arms:
                errors.append("heartbeat before arm")
        elif kind == "event":
            code = row.get("code")
            if not isinstance(code, str) or code not in KNOWN_CODES:
                errors.append("unknown event code: " + str(code))
                continue
            startup_exception = (code in EXCEPTION_CODES and row.get("observation_phase") == "startup"
                                 and _integer(frame) and _integer(header.get("arm_frame")) and frame <= header["arm_frame"])
            if not arms and not startup_exception:
                errors.append("event before arm")
            if not _integer(row.get("pc")) or not _integer(row.get("sr")):
                errors.append("event lacks CPU context")
            details[code] += 1
            if code in EXCEPTION_CODES:
                if (row.get("source") != "native_exception_hook" or row.get("vector") != EXCEPTION_CODES[code]
                        or not isinstance(row.get("observation_phase"), str)
                        or row["observation_phase"] not in {"startup", "armed"}
                        or row.get("native_occurrence") != details[code]
                        or row.get("context_time") != "lua_collection"):
                    errors.append("invalid native exception detail: " + code)
                elif row.get("observation_phase") == "startup" and not startup_exception:
                    errors.append("startup exception collected after the startup boundary")
            result["events"].append(row)

    if len(arms) != 1:
        errors.append("expected exactly one arm event")
    elif arms[0].get("frame") != header.get("arm_frame"):
        errors.append("observer armed on wrong frame")
    counts = footer.get("counts")
    event_counts = footer.get("event_counts")
    if not isinstance(counts, dict) or any(not _integer(v) for v in counts.values()):
        errors.append("invalid observation counters")
        counts = {}
    if not isinstance(event_counts, dict) or any(
            key not in KNOWN_CODES or not _integer(value) for key, value in event_counts.items()):
        errors.append("invalid event counters")
        event_counts = {}
    result["counts"], result["event_counts"] = counts, event_counts
    if require_exceptions:
        validate_exceptions(header, footer, result["events"], counts, event_counts, errors)
    if sprite_tiles is not None:
        samples = counts.get("vram_audit_samples", 0)
        if (header.get("sprite_rom_tiles") != sprite_tiles or samples != len(heartbeats) + 1
                or counts.get("vram_words_compared") != samples * 0x8700
                or counts.get("vram_sprite_lists_checked") != samples * 2
                or not _integer(counts.get("vram_dirty_words_compared"))
                or not _integer(counts.get("vram_tiles_checked"))):
            errors.append("incomplete VRAM readback or sprite coverage")
    for code in details.keys() | event_counts.keys():
        if event_counts.get(code, 0) < details[code] or event_counts.get(code, 0) and not details[code]:
            errors.append("event detail/count mismatch: " + code)
    suppressed = footer.get("details_suppressed")
    if not _integer(suppressed) or suppressed != sum(event_counts.values()) - sum(details.values()):
        errors.append("suppressed-event count mismatch")
    if footer.get("overflow") is not False:
        errors.append("trace overflow or absent overflow indicator")
    if type(footer.get("observer_errors")) is not int or footer["observer_errors"] != 0:
        errors.append("observer error or absent observer health indicator")
    for code in sorted(INCOMPLETE_CODES):
        if event_counts.get(code, 0):
            errors.append("instrumentation continuity failure: " + code)

    armed_frames = footer.get("armed_frames")
    if not _integer(armed_frames):
        errors.append("invalid measured frame count")
    else:
        result["armed_frames"] = armed_frames
        if len(arms) == 1 and _integer(arms[0].get("frame")) and _integer(footer.get("frame")):
            span = footer["frame"] - arms[0]["frame"]
            if armed_frames not in (span, span + 1):
                errors.append("measured frame count contradicts trace span")
            if _number(arms[0].get("time")) and _number(footer.get("time")) and span > 0:
                elapsed = footer["time"] - arms[0]["time"]
                # This is a coarse clock-health check covering 50/60 Hz and
                # callback-boundary jitter, not an LSPC bus timing assertion.
                if elapsed <= 0 or not 45 <= span / elapsed <= 65:
                    errors.append("emulated clock contradicts measured frame span")
            ticks = [arms[0], *heartbeats, footer]
            if any(not _integer(t.get("frame")) for t in ticks):
                errors.append("invalid heartbeat frame")
            elif any(b["frame"] - a["frame"] > 61 for a, b in zip(ticks, ticks[1:])):
                errors.append("heartbeat gap exceeds 61 frames")
        if armed_frames < min_frames:
            result["missing_coverage"].append("armed_frames: %s < %s" % (armed_frames, min_frames))
    for counter, minimum in (BASE_COVERAGE if required is None else required).items():
        if counter not in counts:
            errors.append("missing observation counter: " + counter)
        elif counts[counter] < minimum:
            result["missing_coverage"].append("%s: %s < %s" % (counter, counts[counter], minimum))
    bank_metadata = footer.get("bank_sampling")
    if not isinstance(bank_metadata, dict) or bank_metadata.get("reference_ok") is not True:
        errors.append("bank reference was not validated")
    bank_fields = ("bank_window_samples", "bank_window_resolved", "bank_window_compared",
                   "bank_window_unknown", "bank_window_mismatches", "bank_window_paused_frames",
                   "fixed_window_samples", "fixed_window_mismatches")
    if any(key not in counts for key in bank_fields):
        errors.append("missing bank sampling counters")
    else:
        samples, paused = counts["bank_window_samples"], counts["bank_window_paused_frames"]
        if (samples + paused != armed_frames or counts["fixed_window_samples"] != samples
                or counts["bank_window_resolved"] + counts["bank_window_unknown"] != samples
                or counts["bank_window_compared"] > counts["bank_window_resolved"]
                or not counts["bank_window_unknown"] <= counts["bank_window_mismatches"] <=
                counts["bank_window_unknown"] + counts["bank_window_compared"]):
            errors.append("bank sampling counters contradict measured frames")
        if paused and not (event_counts.get("UNEXPECTED_RESET") or event_counts.get("TAP_GAP")):
            errors.append("bank sampling paused without an observed interruption")
        for prefix, code in (("bank_window", "BANK_WINDOW_MISMATCH"), ("fixed_window", "FIXED_WINDOW_MISMATCH")):
            mismatch = counts[prefix + "_mismatches"]
            if mismatch > samples or mismatch != event_counts.get(code, 0):
                errors.append("bank sampling event/count mismatch: " + code)
    for counter, codes in (("bank_writes", {"BANK_PORT_ALIAS", "BANK_BYTE", "BANK_RANGE", "BANK_IRQ_ACTIVE"}),
                           ("vram_writes", {"VRAM_BYTE"})):
        if max((event_counts.get(c, 0) for c in codes), default=0) > counts.get(counter, 0):
            errors.append("event count exceeds observed " + counter)
    if counts.get("palette_bios_reset_writes", 0) > event_counts.get("PALETTE_ACTIVE_ACCESS", 0):
        errors.append("post-reset BIOS palette count exceeds observed active palette writes")
    result["violations"] = sorted(code for code in ERROR_CODES if event_counts.get(code, 0))
    result["review"] = sorted(code for code in REVIEW_CODES if event_counts.get(code, 0))
    result["integrity_errors"] = list(dict.fromkeys(errors))
    result["status"] = ("INCOMPLETE" if errors else "FAIL" if result["violations"] else
                        "NOT_OBSERVED" if result["missing_coverage"] else
                        "REVIEW" if result["review"] else "PASS")
    return result


def check_control(result, spec, log):
    """A red trace is a successful negative control only for its intended fault."""
    actual = set(result["violations"])
    expected = set(spec["expected_codes"])
    allowed = expected | set(spec.get("allowed_codes", []))
    reasons = []
    integrity = list(result["integrity_errors"])
    expected_gap = bool(spec.get("expected_reset_mapping_gap"))
    review = set(result["review"])
    resets = [e for e in result["events"] if e["code"] == "UNEXPECTED_RESET"]
    if expected_gap:
        # A reset intentionally destroys the continuity of the MVS map. The
        # *control* must detect this interruption; the observation remains
        # INCOMPLETE and can never qualify a game. No unrelated error is waived.
        gaps = [e for e in result["events"] if e["code"] == "TAP_GAP"]
        explicit_gap = (resets and gaps and result["event_counts"].get("TAP_GAP") == len(gaps)
                        and all((e.get("reason"), e.get("mode")) in {
                                    ("write_mapping_changed", "w"), ("write_mapping_changed", "rw"),
                                    ("read_mapping_changed", "r")} and
                                e["time"] >= resets[0]["time"] for e in gaps))
        if explicit_gap:
            integrity = [error for error in integrity
                         if error != "instrumentation continuity failure: TAP_GAP"]
        else:
            reasons.append("expected reset/mapping interruption not fully witnessed")
    if resets and ("UNEXPECTED_RESET" in expected or expected_gap):
        palette = [e for e in result["events"] if e["code"] == "PALETTE_ACTIVE_ACCESS"]
        total = result["event_counts"].get("PALETTE_ACTIVE_ACCESS", 0)
        if (palette and result["counts"].get("palette_bios_reset_writes") == total
                and all(e["time"] >= resets[0]["time"] and 0xc00000 <= e["pc"] < 0xc20000 for e in palette)):
            # A planned reset can reinitialize video on either profile.
            # Retain the indicator in the raw observation.
            review.discard("PALETTE_ACTIVE_ACCESS")
    if integrity or result["missing_coverage"]:
        reasons.append("control observation is incomplete")
    if not expected <= actual:
        reasons.append("expected fault not detected: " + ", ".join(sorted(expected - actual)))
    if actual - allowed:
        reasons.append("unexpected fault: " + ", ".join(sorted(actual - allowed)))
    expected_review = set(spec.get("expected_review_codes", []))
    if review != expected_review:
        reasons.append("missing or unexpected review indicator")
    markers = [line for line in log.splitlines() if line.startswith("HW_FIXTURE_RESULT ")]
    marker = re.fullmatch(r"HW_FIXTURE_RESULT case=" + re.escape(spec["name"]) +
                          r" synthetic=1 cpu_executed=1 loops_seen=([1-9][0-9]*) resets_requested=([01]) PASS",
                          markers[0]) if len(markers) == 1 else None
    if marker is None or int(marker[2]) != int(spec["name"] == "reset"):
        reasons.append("CPU execution witness absent or duplicated")
    if "fault_address" in spec:
        fault_markers = [line for line in log.splitlines() if line.startswith("HW_FIXTURE_INJECTION ")]
        expected_marker = ("HW_FIXTURE_INJECTION case=%s origin=emulator_fault_injection "
                           "address=%06x restored=1 PASS" % (spec["name"], spec["fault_address"]))
        if fault_markers != [expected_marker]:
            reasons.append("explicit synthetic ROM corruption/recovery witness absent or duplicated")
    if "exception_vector" in spec:
        expected_marker = ("HW_FIXTURE_EXCEPTION case=%s vector=%d phase=%s recovered=1 PASS" %
                           (spec["name"], spec["exception_vector"], spec.get("exception_phase", "armed")))
        markers = [line for line in log.splitlines() if line.startswith("HW_FIXTURE_EXCEPTION ")]
        if markers != [expected_marker]:
            reasons.append("CPU exception handler/recovery witness absent or duplicated")
        wanted = expected | expected_review
        phase = spec.get("exception_phase", "armed")
        for code in wanted & EXCEPTION_CODES.keys():
            if not any(e["code"] == code and e.get("observation_phase") == phase for e in result["events"]):
                reasons.append("exception was not observed in the required phase: " + phase)
    if spec.get("video"):
        marker = f"HW_FIXTURE_VIDEO case={spec['name']} fixed_and_sprite_words=10 PASS"
        if log.splitlines().count(marker) != 1:
            reasons.append("synthetic FIX and sprite word checks are absent or duplicated")
        if spec["name"] == "vram_readback":
            for address in (0x0040, 0x7123):
                marker = f"HW_FIXTURE_VRAM_INJECTION address={address:04x} restored=1"
                if log.splitlines().count(marker) != 1 or not any(
                        e["code"] == "VRAM_READBACK_MISMATCH" and e.get("vram_address") == address
                        for e in result["events"]):
                    reasons.append(f"synthetic corruption not witnessed and restored at {address:04x}")
    return {"status": "FAIL" if reasons else "PASS", "reasons": reasons,
            "expected_codes": sorted(expected), "observed_codes": sorted(actual),
            "expected_review_codes": sorted(expected_review),
            "expected_observation_status": "INCOMPLETE" if expected_gap else "FAIL" if expected else "REVIEW" if expected_review else "PASS"}


def profile(value):
    if not re.fullmatch(r"(aes|neogeo):[a-zA-Z0-9_]+", value):
        raise argparse.ArgumentTypeError("profile must be aes:BIOS or neogeo:BIOS")
    return value


def environment(extra):
    # Do not let a previous analysis session choose scripts, game or probe data.
    cleaned = {k: v for k, v in os.environ.items()
               if not k.startswith("WHPR_") and k not in {
                   "DRIVE_SCRIPT", "OUT", "TILES", "MODE", "GAME", "S", "T", "TAG", "CASE", "D", "DM"}}
    cleaned.update({k: str(v) for k, v in extra.items()})
    return cleaned


def command(executable, selected_profile, cartridge, rompath, hashpath, seconds):
    system, bios = selected_profile.split(":", 1)
    return [executable, system, "-bios", bios,
            *(["-cart", cartridge] if system == "aes" else [cartridge]),
            "-rompath", rompath, "-hashpath", str(hashpath), "-noreadconfig", "-noautosave",
            "-skip_gameinfo", "-video", "none", "-sound", "none", "-nothrottle",
            "-debug", "-debugger", "none",
            "-autoboot_delay", "0", "-seconds_to_run", str(seconds),
            *(["-log"] if system == "neogeo" else []),
            "-autoboot_script", str(SCRIPTS / "drive.lua")]


def execute(cmd, dest, env, timeout):
    log_path = dest / "run.log"
    failure, returncode = None, None
    with tempfile.TemporaryDirectory(prefix="whpr-hardware-") as cwd:
        try:
            with log_path.open("wb") as log:
                completed = subprocess.run(cmd, cwd=cwd, env=env, stdout=log,
                                           stderr=subprocess.STDOUT, timeout=timeout, check=False)
            returncode = completed.returncode
        except subprocess.TimeoutExpired:
            failure = "real-time timeout after %s seconds" % timeout
        except OSError as exc:
            failure = str(exc)
        emulator_log = Path(cwd) / "error.log"
        if emulator_log.is_file():
            shutil.copyfile(emulator_log, dest / "mame-error.log")
    log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
    if RUNTIME_ERROR.search(log):
        failure = "Lua/emulator runtime error; see run.log"
    return returncode, failure, log


def aggregate(statuses):
    for status in ("FAIL", "INCOMPLETE", "NOT_OBSERVED", "REVIEW"):
        if status in statuses:
            return status
    return "PASS" if statuses else "NOT_OBSERVED"


def write_report(dest, report):
    (dest / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = ["# WHPR hardware-contract bench", "", "Status: **%s**" % report["status"], "",
             "Scope: " + report["scope"], "",
             "Physical AES/MVS, NeoSD, BackBit and MiSTer: **NOT RUN**.", "",
             "The synthetic controls validate sensors; they do not execute or qualify WHPR.", ""]
    lines += ["Bus and bank contracts begin at frame 500. Native CPU exceptions are retained from observer registration, including the startup interval.",
              "Bank identity uses seven sampled words per window per frame; this is not full-ROM integrity or between-frame coverage.",
              "Native bus-error vector 2 is monitored but has no injected CPU control in this suite; it is **NOT EXERCISED**.", ""]
    if report.get("error"):
        lines += ["Error: " + report["error"], ""]
    lines += ["| Profile | Case | Run/control verdict | Raw observation | Evidence |", "|---|---|---|---|---|"]
    for row in report.get("runs", []):
        lines.append("| %s | %s | %s | %s | %s |" % (row["profile"], row["case"], row["status"],
                     row.get("observation", {}).get("status", "NOT RECORDED"), row["evidence"]))
    lines += ["", "## Evidence and limits", "",
              "Each run preserves raw JSONL observations, the MAME log, CPU context, coverage and source hashes.",
              "PASS requires complete tracing, measured activity and the scenario's own assertions.",
              "INCOMPLETE and NOT_OBSERVED never count as a successful qualification.",
              "REVIEW means an indicator needs examination; it is not proof of a physical fault.",
              "No automatic retry hides an intermittent failure. Every repetition remains in this report.", ""]
    (dest / "report.md").write_text("\n".join(lines), encoding="utf-8")


def prepare_game(args, dest):
    paths = [Path(p).expanduser().resolve() for p in args.rompath.split(";")]
    archive = next((candidate for p in paths for candidate in (p / "whpdm.zip", p / "neogeo/whpdm.zip")
                    if candidate.is_file()), None)
    if archive is None:
        raise ValueError("whpdm.zip is missing; reconstruct it with the published patcher and your original WHP.zip")
    xml = args.hashpath.expanduser().resolve() / "neogeo.xml"
    software = ET.parse(xml).getroot().find("./software[@name='whpdm']")
    if software is None or software.find("./part/feature[@name='slot'][@value='rom']") is None:
        raise ValueError("software list must declare whpdm slot=rom; use the kit's neogeo.xml")
    with ZipFile(archive) as chips:
        for name, size in GAME_PROGRAM_CHIPS:
            if chips.getinfo(name).file_size != size:
                raise ValueError("this bench profile requires the compact 8 MiB WHPR program: " + name)
        program = b"".join(chips.read(name) for name, _ in GAME_PROGRAM_CHIPS)
    program_path = dest / "program.bin"
    program_path.write_bytes(program)
    return {"rompath": ";".join(map(str, paths)), "hashpath": str(xml.parent),
            "zip": str(archive), "sha256": sha256(archive), "program": str(program_path),
            "xml": str(xml), "program_sha256": hashlib.sha256(program).hexdigest(), "xml_sha256": sha256(xml)}


def verify_game_media(staged):
    """Check actual staged ROM bytes against the software list MAME will load."""
    xml = Path(staged["hashpath"]) / "neogeo.xml"
    software = ET.parse(xml).getroot().findall("./software[@name='whpdm']")
    if len(software) != 1:
        raise ValueError("neogeo.xml must contain exactly one whpdm entry")
    parts = software[0].findall("./part")
    if len(parts) != 1 or parts[0].get("interface") != "neo_cart":
        raise ValueError("neogeo.xml must contain a single Neo Geo cart part for whpdm")
    part = parts[0]
    slots = part.findall("./feature[@name='slot']")
    if len(slots) != 1 or slots[0].get("value") != "rom":
        raise ValueError("software list must declare whpdm slot=rom; use the kit's neogeo.xml")
    program_area = part.find("./dataarea[@name='maincpu']")
    expected_offset = 0
    program_nodes = [] if program_area is None else program_area.findall("./rom")
    if len(program_nodes) != len(GAME_PROGRAM_CHIPS) or int(program_area.get("size", "0"), 0) != 0x800000:
        raise ValueError("invalid compact program layout in neogeo.xml")
    for node, (name, size) in zip(program_nodes, GAME_PROGRAM_CHIPS):
        if (node.get("name") != name or int(node.get("size", "0"), 0) != size
                or int(node.get("offset", "-1"), 0) != expected_offset
                or node.get("loadflag") != "load16_word_swap"):
            raise ValueError("invalid compact program layout in neogeo.xml: " + name)
        expected_offset += size
    entries = part.findall("./dataarea/rom")
    names = [node.get("name") for node in entries]
    if not all(names) or len(names) != len(set(names)):
        raise ValueError("duplicate or unnamed ROM in the whpdm software-list entry")
    program = hashlib.sha256()
    with ZipFile(staged["zip"]) as chips:
        members = Counter(info.filename for info in chips.infolist() if not info.is_dir())
        for node, name in zip(entries, names):
            if members[name] != 1:
                raise ValueError("expected exactly one member in whpdm.zip: " + name)
            size = int(node.get("size", "0"), 0)
            if size <= 0 or chips.getinfo(name).file_size != size:
                raise ValueError("whpdm.zip and neogeo.xml disagree on size: " + name)
            data = chips.read(name)
            if (f"{crc32(data):08x}" != node.get("crc", "").lower()
                    or hashlib.sha1(data).hexdigest() != node.get("sha1", "").lower()):
                raise ValueError("whpdm.zip and neogeo.xml disagree on CRC32/SHA-1: " + name)
            if node in program_nodes:
                program.update(data)
    if program.hexdigest() != sha256(staged["program"]):
        raise ValueError("staged program reference differs from the verified cartridge")
    sprites = part.find("./dataarea[@name='sprites']")
    size = int(sprites.get("size", "0"), 0) if sprites is not None else 0
    if size <= 0 or size % 128:
        raise ValueError("invalid sprite ROM capacity in neogeo.xml")
    return len(entries), size // 128


def missing_continue_captures(directory, log, case):
    """Require both artefacts and the matching Lua completion marker."""
    markers = re.findall(rf"^CONTINUE_EVENT case={re.escape(case)} event=capture_(\S+) frame=(\d+) ", log, re.M)
    png_end = b"\x00\x00\x00\x00IEND\xaeB`\x82"
    dump_end = b"END WHPR CAPTURE\n"
    missing = []
    for tag in CONTINUE_CAPTURES:
        frames = [frame for label, frame in markers if label == tag]
        if len(frames) != 1:
            missing.append(tag)
            continue
        try:
            with (directory / (tag + ".png")).open("rb") as image:
                png_ok = image.read(8) == b"\x89PNG\r\n\x1a\n"
                image.seek(-len(png_end), os.SEEK_END)
                png_ok = png_ok and image.read() == png_end
            with (directory / (tag + ".txt")).open("rb") as dump:
                dump_ok = dump.readline().startswith(f"frame={frames[0]} ".encode("ascii"))
                dump.seek(-len(dump_end), os.SEEK_END)
                dump_ok = dump_ok and dump.read() == dump_end
        except OSError:
            png_ok = dump_ok = False
        if not png_ok or not dump_ok:
            missing.append(tag)
    return missing


def run_bench(args, dest, report):
    executable = shutil.which(args.mame)
    if executable is None:
        raise ValueError("MAME executable not found: " + args.mame)
    # Keep the configured path so later rechecks also detect a symlink target
    # changing to a different executable with otherwise identical bytes.
    executable = str(Path(executable).absolute())
    version = subprocess.check_output([executable, "-version"], env=environment({}),
                                      text=True, timeout=30).strip()
    report["mame"] = {"path": executable, "version": version, "sha256": sha256(executable),
                      "validated_api_reference": "0.276", "reference_version": version.startswith("0.276")}
    report["source_sha256"] = source_hashes()
    if args.mode == "selftest":
        from hardware_fixture import build_fixture, CASES, VIDEO_CASES, SPRITE_BYTES
        fixture = build_fixture(dest / "fixture")
        report["fixture"] = fixture
        selected = args.case or list(CASES)
        invalid = set(selected) - CASES.keys()
        if invalid:
            raise ValueError("unknown control: " + ", ".join(sorted(invalid)))
        bios_paths = getattr(args, "rompath_override", None) or str(args.bios_dir.expanduser().resolve())
        rompath = str(fixture["rompath"]) + ";" + bios_paths
        hashpath = fixture["hashpath"]
    else:
        selected = list(GAME_CASES) if args.all else (args.case or ["normal", "deathmatch", "two_players", *CONTINUE_CASES])
        if set(selected) - set(GAME_CASES):
            raise ValueError("unknown game case")
        game = prepare_game(args, dest)
        report["game"] = game
        rompath, hashpath = game["rompath"], game["hashpath"]
    report["bios_sha256"] = {str(candidate): sha256(candidate)
                            for directory in rompath.split(";") for name in ("aes.zip", "neogeo.zip")
                            for candidate in (Path(directory) / name,) if candidate.is_file()}
    assets = fixture if args.mode == "selftest" else game
    selected = list(dict.fromkeys(selected))
    profiles = list(dict.fromkeys(args.profile or ["aes:unibios40", "neogeo:euro"]))
    staged = stage_assets(dest / "runtime-assets", cartridge_zip=assets["zip"],
                          software_list=Path(hashpath) / "neogeo.xml", program=assets["program"],
                          bios_paths=[Path(p) for p in rompath.split(";")], profiles=profiles)
    report["assets"] = staged
    rompath, hashpath = staged["rompath"], staged["hashpath"]
    report["inputs"] = capture_inputs({"emulator": executable})
    report["input_check_scope"] = (
        "Closed ROM/hash paths, full origin/runtime file hashes, runtime inventory and configured/resolved paths before and after each run; "
        "does not detect a temporary change fully restored between checks or identify host shared libraries.")
    if args.mode == "run":
        members, game_sprite_tiles = verify_game_media(staged)
        report["game"].update(verified_rom_members=members, sprite_rom_tiles=game_sprite_tiles)
        # A game verdict depends on functioning sensors in this exact MAME /
        # BIOS environment. Re-run the controls, rather than accepting a stale
        # report from another executable, script revision or BIOS profile.
        control_dir = dest / "sensor-controls"
        control_dir.mkdir()
        control_report = {"schema": 1, "status": "INCOMPLETE", "runs": [],
                          "scope": "synthetic sensor controls only", "physical_hardware": "NOT RUN"}
        control_args = argparse.Namespace(mode="selftest", mame=executable, bios_dir=None,
                                          rompath_override=rompath, case=None, profile=profiles,
                                          repeat=1, timeout=args.timeout)
        try:
            run_bench(control_args, control_dir, control_report)
        finally:
            write_report(control_dir, control_report)
        report["sensor_controls"] = {"status": control_report["status"],
                                     "report": "sensor-controls/report.json",
                                     "sha256": sha256(control_dir / "report.json")}
        if control_report["status"] != "PASS":
            raise ValueError("sensor controls failed; game qualification blocked, see sensor-controls/report.json")
    for selected_profile in profiles:
        for case in selected:
            for repetition in range(1, args.repeat + 1):
                name = "%s-%s-%02d" % (selected_profile.replace(":", "-"), case, repetition)
                out = dest / name
                out.mkdir()
                session = uuid.uuid4().hex
                trace = out / "trace.jsonl"
                extra = {"WHPR_HW_TRACE": str(trace), "WHPR_HW_SESSION": session, "WHPR_HW_CASE": case,
                         "WHPR_HW_PROFILE": selected_profile, "WHPR_HW_ARM_FRAME": "500",
                         "WHPR_HW_PROGRAM": staged["program"], "WHPR_HW_EXCEPTIONS": "1"}
                required = dict(BASE_COVERAGE)
                sprite_tiles = None
                if args.mode == "run" or case in VIDEO_CASES:
                    sprite_tiles = game_sprite_tiles if args.mode == "run" else SPRITE_BYTES // 128
                    extra["WHPR_HW_SPRITE_TILES"] = sprite_tiles
                    required.update(vram_audit_samples=2, vram_address_checks=1, vram_dirty_words_compared=1)
                    if args.mode == "selftest":
                        required.update(vram_tiles_checked=1, **{f"vram_writes_{region}": 1
                                                              for region in ("scb1", "scb2", "scb3", "scb4", "fix")})
                scenario_error = None
                missing_captures = None
                inputs_before = check_inputs(report["inputs"]) + check_assets(staged)
                if inputs_before:
                    code, cmd, log = None, None, ""
                    error = "input identity changed before this run; execution blocked"
                elif args.mode == "selftest":
                    extra["DRIVE_SCRIPT"] = str(SCRIPTS / "hardware_fixture.lua")
                    cmd = command(executable, selected_profile, fixture["cartridge"], rompath, hashpath, 20)
                    code, error, log = execute(cmd, out, environment(extra), args.timeout)
                elif case in CONTINUE_CASES:
                    capture = out / "captures"
                    capture.mkdir()
                    extra.update(DRIVE_SCRIPT=str(SCRIPTS / "hardware_continue.lua"),
                                 WHPR_HW_CAPTURE_DIR=str(capture))
                    cmd = command(executable, selected_profile, "whpdm", rompath, hashpath, 220)
                    code, error, log = execute(cmd, out, environment(extra), args.timeout)
                    scenario_error = test_modes.scenario_result(case, log.splitlines())
                    missing_captures = missing_continue_captures(capture, log, case)
                    required.update(dm_frames=240, continue_frames=1, mode_entries=2)
                else:
                    system, bios = selected_profile.split(":", 1)
                    execution = {}
                    raster_pc = test_modes.raster_write_pc([Path(p) for p in rompath.split(";")]) if case in test_modes.BACKGROUND_CASES else None
                    scenario_error = test_modes.run_scenario(
                        case, executable, rompath, out, args.timeout, raster_pc,
                        hashpath=Path(hashpath), system=system, bios=bios,
                        stage_banks=test_modes.COMPACT_STAGE_BANKS, program=Path(staged["program"]),
                        extra_env=extra, execution=execution)
                    log_path = out / (case + ".log")
                    log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
                    code, error = execution.get("returncode"), execution.get("error")
                    if RUNTIME_ERROR.search(log):
                        error = "Lua/emulator runtime error; see scenario log"
                    cmd = execution.get("command")
                inputs_after = check_inputs(report["inputs"]) + check_assets(staged)
                observation = validate_trace(trace, session=session, case=case, profile=selected_profile,
                                             required=required, returncode=code, runtime_error=error, sprite_tiles=sprite_tiles)
                current_sources = source_hashes()
                changed_sources = sorted(key for key in report["source_sha256"].keys() | current_sources.keys()
                                         if report["source_sha256"].get(key) != current_sources.get(key))
                if changed_sources:
                    observation["integrity_errors"].append("bench sources changed during this suite")
                    observation["status"] = "INCOMPLETE"
                if inputs_before or inputs_after:
                    observation["integrity_errors"].append("execution input identity changed during this suite")
                    observation["status"] = "INCOMPLETE"
                watchdog_messages = 0
                for log_file in out.glob("*mame-error.log"):
                    watchdog_messages += log_file.read_text(encoding="utf-8", errors="replace").count(
                        "watchdog_fired: reset issued")
                row = {"profile": selected_profile, "case": case, "repetition": repetition,
                       "session": session, "evidence": name, "command": cmd, "returncode": code,
                       "observation": observation, "changed_sources": changed_sources,
                       "input_changes_before": inputs_before, "input_changes_after": inputs_after,
                       "mame_watchdog_log_messages": watchdog_messages,
                       "reset_cause_note": "Log messages concern the whole run; individual reset callbacks remain unattributed."}
                if args.mode == "selftest":
                    spec = {**CASES[case], "name": case, "video": case in VIDEO_CASES,
                            "expected_reset_mapping_gap": selected_profile.split(":", 1)[0] in
                            CASES[case].get("expected_reset_mapping_gap_systems", [])}
                    row["control"] = check_control(observation, spec, log)
                    row["status"] = row["control"]["status"]
                else:
                    row["scenario_error"] = scenario_error
                    row["status"] = observation["status"]
                    if scenario_error:
                        row["status"] = aggregate([row["status"], "FAIL" if code == 0 and not error else "INCOMPLETE"])
                    if missing_captures is not None:
                        row["continue_visuals"] = {"missing": missing_captures, "colour_and_background": "NOT ASSESSED"}
                        if missing_captures:
                            row["status"] = aggregate([row["status"], "INCOMPLETE"])
                row["evidence_sha256"] = {str(p.relative_to(out)): sha256(p) for p in sorted(out.rglob("*")) if p.is_file()}
                (out / "result.json").write_text(json.dumps(row, indent=2) + "\n", encoding="utf-8")
                report["runs"].append(row)
                report["status"] = aggregate([r["status"] for r in report["runs"]])
                write_report(dest, report)
                print("%s: %s (trace=%s)" % (name, row["status"], observation["status"]), flush=True)
                if inputs_before or inputs_after:
                    raise ValueError("input identity changed; remaining executions blocked, see recorded input changes")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    for mode in ("selftest", "run"):
        command_parser = sub.add_parser(mode)
        command_parser.add_argument("--mame", default="mame")
        command_parser.add_argument("--output", type=Path, required=True, help="New evidence directory; existing paths are rejected")
        command_parser.add_argument("--profile", type=profile, action="append")
        command_parser.add_argument("--case", action="append")
        command_parser.add_argument("--repeat", type=int, default=1)
        command_parser.add_argument("--timeout", type=float, default=240)
        if mode == "selftest":
            command_parser.add_argument("--bios-dir", type=Path, required=True)
        else:
            command_parser.add_argument("--rompath", required=True, help="Semicolon-separated MAME ROM/BIOS directories")
            command_parser.add_argument("--hashpath", type=Path, required=True)
            command_parser.add_argument("--all", action="store_true", help="All 38 existing cases plus the two Continue paths")
    args = parser.parse_args(argv)
    if not 1 <= args.repeat <= 100 or not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--repeat must be 1..100 and --timeout positive and finite")
    dest = args.output.expanduser().resolve()
    try:
        dest.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        parser.error("output already exists; choose a fresh directory to prevent stale evidence")
    report = {"schema": 1, "status": "INCOMPLETE", "runs": [],
              "scope": "synthetic sensor controls only" if args.mode == "selftest" else "WHPR game paths in MAME",
              "physical_hardware": "NOT RUN", "unexecuted_game_paths": "NOT QUALIFIED"}
    try:
        run_bench(args, dest, report)
    except Exception as exc:
        report["status"] = aggregate([r["status"] for r in report["runs"]] + ["INCOMPLETE"])
        report["error"] = type(exc).__name__ + ": " + str(exc)
        print("INCOMPLETE: " + str(exc), file=sys.stderr)
    finally:
        write_report(dest, report)
    return 0 if report["status"] == "PASS" else 2 if report["status"] in {"INCOMPLETE", "NOT_OBSERVED"} else 1


if __name__ == "__main__":
    raise SystemExit(main())

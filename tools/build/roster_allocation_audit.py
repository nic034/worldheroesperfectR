#!/usr/bin/env python3
"""Read-only, pinned padding/space feasibility audit for a separate state row.

Uniform 00/FF padding is a necessary screening heuristic only, not a proof of
unused storage. This command never allocates space, rewrites either ROM, or
emits game assets. A future ownership audit must cover indirect/PC-relative
references, tables, execution, bank switching, and hardware behavior.
"""
import argparse
from bisect import bisect_left
import hashlib
import json
import re
import struct
from pathlib import Path
from zipfile import ZipFile

import fighter_contract as fc
import roster
import roster_integration_audit as preflight
from preview_rom import P1, P2, word_swap
from turbo_preview import (ORIGIN, LIMIT, MOTION_ORIGIN, MOTION_LIMIT,
                           RECOVERY_ORIGIN, RECOVERY_LIMIT, ROSTER_ORIGIN)
from jungle_be1_raster import CLASSIFIER, CLASSIFIER_END

WINDOW = preflight.WINDOW
BANK_BASE = 0x200000
MIN_HELPER_CANDIDATE = 64
# Protective exclusions are intentionally broader than any particular payload.
# These are documented reservations or known live data, not a complete map.
FIXED_EXCLUSIONS = (
    (0, 0x20000, "low program: conservative screening exclusion"),
    (ORIGIN, LIMIT, "Turbo selector"),
    (MOTION_ORIGIN, MOTION_LIMIT, "Turbo movement"),
    (RECOVERY_ORIGIN, RECOVERY_LIMIT, "Turbo recovery reservation"),
    (ROSTER_ORIGIN, ROSTER_ORIGIN + roster.SELECTOR_RESERVATION_SIZE,
     "reserved selector relocation"),
    (CLASSIFIER, CLASSIFIER_END, "Jungle raster classifier"),
    (0x4D564, 0x4DA18, "existing debug-region patches"),
    (roster.CLASS_TABLE, roster.SCRIPT_TABLE + roster.NATIVE_STATES * 4,
     "native classes, intervening data and script pointers"),
)
BANK_EXCLUSIONS = (
    # A conservative common-bank exclusion covering DM stage/code/data
    # regions and the bank selector/register tail across the compact banks.
    (0x2F7800, 0x300000, "DM stage/code/data and bank-register region"),
)
UNIFORM = re.compile(rb"\x00{2,}|\xff{2,}")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def uniform_runs(data, base=0):
    """Return all disjoint homogeneous-padding intervals, before alignment."""
    return [(base + m.start(), base + m.end()) for m in UNIFORM.finditer(data)]


def subtract_intervals(runs, exclusions):
    """Subtract protected intervals; retain fragmented, disjoint candidates."""
    pieces = list(runs)
    for start, end in sorted(exclusions):
        require(start < end, "Invalid exclusion interval")
        after = []
        for left, right in pieces:
            if right <= start or end <= left:
                after.append((left, right))
            else:
                if left < start:
                    after.append((left, start))
                if end < right:
                    after.append((end, right))
        pieces = after
    return pieces


def word_aligned(runs):
    """Trim odd endpoints; no zero-length or reversed interval may survive."""
    result = []
    for left, right in runs:
        left = (left + 1) & ~1
        right &= ~1
        if left < right:
            result.append((left, right))
    return result


def intersect_runs(left, right):
    """Intersect disjoint sorted lists without merging adjacent fill changes."""
    i, j, result = 0, 0, []
    while i < len(left) and j < len(right):
        a, b = left[i]
        c, d = right[j]
        if max(a, c) < min(b, d):
            result.append((max(a, c), min(b, d)))
        if b <= d:
            i += 1
        if d <= b:
            j += 1
    return result


def common_runs(windows, base=BANK_BASE):
    """Find ranges independently homogeneous in every combat window."""
    require(bool(windows), "At least one window required")
    require(len({len(window) for window in windows}) == 1, "Window sizes differ")
    common = uniform_runs(windows[0], base)
    for window in windows[1:]:
        if not common:
            break
        # Once the intersection is sparse, scan only the surviving intervals.
        # Clip each regex independently: adjacent intervals may represent a
        # fill transition in an earlier bank and must never be merged.
        # For fragmented/dense input, a single regex pass remains cheaper.
        if len(common) <= 1024 and sum(b - a for a, b in common) < len(window) // 2:
            # Intersections shorter than two bytes are safely omitted here:
            # subsequent intersections cannot turn them into aligned words.
            common = [
                (base + match.start(), base + match.end())
                for a, b in common
                for match in UNIFORM.finditer(window, a - base, b - base)
            ]
        else:
            common = intersect_runs(common, uniform_runs(window, base))
    return word_aligned(common)


def interval_record(interval):
    a, b = interval
    return {"start": hex(a), "end_exclusive": hex(b), "size_bytes": b - a}



def exclude_runs_with_entries(runs, targets):
    """Drop every entire candidate intersecting a known absolute entry point."""
    targets = sorted(set(targets))
    candidates, hits = [], 0
    for a, b in runs:
        first, last = bisect_left(targets, a), bisect_left(targets, b)
        if first != last:
            hits += last - first
        else:
            candidates.append((a, b))
    return candidates, hits

def report_intervals(runs, minimum=MIN_HELPER_CANDIDATE, count=12):
    relevant = sorted((r for r in runs if r[1] - r[0] >= minimum),
                      key=lambda r: (r[0] - r[1], r[0]))
    return {"largest_bytes": max((b - a for a, b in runs), default=0),
            "candidate_minimum_bytes": minimum,
            "candidate_count": len(relevant),
            "largest_candidate_intervals": [interval_record(r) for r in relevant[:count]]}


def summarize_capacities(runs, capacities):
    return {name: {"required_bytes": size,
                   "contiguous_candidate_count": sum(end - start >= size for start, end in runs)}
            for name, size in capacities.items()}


def split_row_possible(fixed, banked):
    """Conservative candidate-only test; class/pointer rows remain contiguous."""
    class_size, pointer_size = fc.CLASS_ROW_SIZE, fc.POINTER_ROW_SIZE
    if not any(b - a >= pointer_size for a, b in fixed + banked):
        return False
    # Class and pointer runs must be different (or one holds both).
    all_runs = fixed + banked
    for i, (a, b) in enumerate(all_runs):
        if b - a >= class_size + pointer_size:
            return True
        if b - a >= pointer_size and any(j != i and d - c >= class_size
                                          for j, (c, d) in enumerate(all_runs)):
            return True
    return False


def screen_fixed_address_patterns(program_windows, runs):
    """Count word-aligned big-endian longs targeting class-sized candidates.

    This deliberately includes data patterns and false positives, not just
    decoded instructions. A hit makes a candidate suspicious, while no hit
    cannot establish absence of indirect or PC-relative references.
    """
    ranges = sorted((a, b) for a, b in runs if b - a >= fc.CLASS_ROW_SIZE)
    starts = [a for a, _ in ranges]
    counts = [0 for _ in ranges]
    if ranges:
        for window in program_windows:
            require(len(window) % 4 == 0, "Unaligned program window")
            for offset in (0, 2):
                segment = memoryview(window)[offset:len(window) - offset]
                for value, in struct.iter_unpack(">I", segment):
                    if starts[0] <= value < ranges[-1][1]:
                        i = bisect_left(starts, value + 1) - 1
                        if value < ranges[i][1]:
                            counts[i] += 1
    return [{"start": hex(a), "end_exclusive": hex(b),
             "size_bytes": b - a, "aligned_long_pattern_hits": count}
            for (a, b), count in zip(ranges, counts)]


def fragmented_shape(runs):
    """Three distinct 512-byte candidates plus a separate class interval.

    This is only a capacity screen, not an allocator or an ownership claim.
    It intentionally does not pack multiple pages into one run.
    """
    pages = sum(b - a >= 512 for a, b in runs)
    classes = sum(b - a >= fc.CLASS_ROW_SIZE for a, b in runs)
    return {"script_page_bytes": 512, "page_count": 3,
            "page_sized_candidate_count": pages,
            "class_sized_candidate_count": classes,
            "fits_four_distinct_padding_runs": pages >= 3 and classes >= 4,
            "ownership_proven": False}


def audit_cpu_windows(p1, p2):
    require(len(p1) == 2 * WINDOW and len(p2) == 6 * WINDOW, "Unexpected compact program layout")
    # Verify the previously pinned reader ABIs and native pointer ranges.
    preflight.audit_readers(p1)
    fixed = p1[:WINDOW]
    selectors = preflight.COMBAT_SELECTORS
    banks = [p1[WINDOW:] if selector == 0 else
             p2[(selector - 1) * WINDOW:selector * WINDOW] for selector in selectors]
    fixed_raw = word_aligned(uniform_runs(fixed))
    common_raw = common_runs(banks)
    fixed_candidates = word_aligned(subtract_intervals(
        fixed_raw, [(start, end) for start, end, _ in FIXED_EXCLUSIONS]))
    common_candidates = word_aligned(subtract_intervals(
        common_raw, [(start, end) for start, end, _ in BANK_EXCLUSIONS]))
    capacities = {
        "new_state_row": fc.STATE_ROW_SIZE,
        "new_class_row": fc.CLASS_ROW_SIZE,
        "new_pointer_row": fc.POINTER_ROW_SIZE,
        "full_class_relocation": fc.EXTENDED_STATE_COUNT,
        "full_pointer_relocation": fc.EXTENDED_STATE_COUNT * 4,
        "full_combined_relocation": fc.EXTENDED_STATE_COUNT * 5,
    }
    # Exclude exact existing script entry points from class/pointer padding
    # considerations too. Such points aren't the only way a range may be live.
    script_pointers = set(struct.unpack_from(f">{roster.NATIVE_STATES}I", fixed, roster.SCRIPT_TABLE))
    fixed_candidates, fixed_hits = exclude_runs_with_entries(fixed_candidates, script_pointers)
    common_candidates, bank_hits = exclude_runs_with_entries(common_candidates, script_pointers)
    return {
        "status": "SCREENING_ONLY",
        "selectable": False,
        "allocation_proven": False,
        "rom_written": False,
        "fixed_raw_uniform_padding": report_intervals(fixed_raw),
        "bank_raw_uniform_padding": [
            {"selector": selector, "sha256": hashlib.sha256(bank).hexdigest(),
             **report_intervals(word_aligned(uniform_runs(bank, BANK_BASE)), count=3)}
            for selector, bank in zip(selectors, banks)
        ],
        "common_raw_uniform_padding": report_intervals(common_raw),
        "fixed_exclusions": [{**interval_record((a, b)), "reason": note}
                             for a, b, note in sorted(FIXED_EXCLUSIONS)],
        "common_bank_exclusions": [{**interval_record((a, b)), "reason": note}
                                   for a, b, note in sorted(BANK_EXCLUSIONS)],
        "native_script_entry_pointer_hits_excluded": {
            "fixed": fixed_hits, "common_bank": bank_hits},
        "fixed_after_exclusions": {**report_intervals(fixed_candidates),
                                   "capacity": summarize_capacities(fixed_candidates, capacities)},
        "common_after_exclusions": {**report_intervals(common_candidates),
                                    "capacity": summarize_capacities(common_candidates, capacities)},
        "fragmented_fixed_row_screen": fragmented_shape(fixed_candidates),
        "fixed_class_sized_address_pattern_screen": screen_fixed_address_patterns(
            [fixed, p1[WINDOW:], *[p2[i*WINDOW:(i+1)*WINDOW] for i in range(6)]],
            fixed_candidates),
        "split_class_and_pointer_contiguous_candidate_exists": split_row_possible(
            fixed_candidates, common_candidates),
        "limitations": [
            "Each candidate is word-aligned, homogeneous 00 or FF per relevant window.",
            "A fill run can be live data; any candidate containing an existing script entry point is excluded in full.",
            "Exclusion of known reservations and entry points is not a free-space proof.",
            "Aligned long matches are possible references, not a decoded reachability proof; no-match intervals can still be live.",
            "The same address must be available in normal and all five Death Match combat windows.",
            "Selector bank 1 is not a combat window and does not participate in the common scan.",
            "Fragmented pointers or moved live tables need a different reader/ownership design; no timing claim is made.",
            "Neither newly authored script/graphics resources nor semantic validation are performed.",
        ],
    }


def audit(source):
    with ZipFile(source / "whpdm.zip") as archive:
        p1, p2 = archive.read(P1), archive.read(P2)
    require(tuple(hashlib.sha1(data).hexdigest() for data in (p1, p2))
            == preflight.RELEASE_PROGRAM, "Unsupported program pair; re-audit allocation before use")
    return {"p1_sha256": hashlib.sha256(p1).hexdigest(),
            "p2_sha256": hashlib.sha256(p2).hexdigest(),
            **audit_cpu_windows(word_swap(p1), word_swap(p2))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Patcher OUT folder")
    parser.add_argument("--report", type=Path, help="Write a new JSON report (never overwrite)")
    args = parser.parse_args()
    result = json.dumps(audit(args.source), indent=2) + "\n"
    if args.report:
        with args.report.open("x", encoding="utf-8") as out:
            out.write(result)
    else:
        print(result, end="")


if __name__ == "__main__":
    main()

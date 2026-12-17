"""Synthetic attack-directory fixtures; no game data is included."""
from dataclasses import replace
import hashlib
import struct
import unittest

from attack_contract import (
    ATTACK_DIRECTORY_BASE, ATTACK_ROW_BYTES, ATTACK_ROWS_BASE, ATTACK_ROWS_END,
    AttackRegionReservation, BANK_END, BANK_SIZE, BANK_START, COLLISION_BASE,
    COLLISION_POINTER_END, COLLISION_SITE, COMBAT_WINDOWS, DIRECTORIES, GROUP_COUNT,
    NATIVE_AND_SYSTEM_ATTACK_COUNT, REQUIRED_EVIDENCE, SYSTEM_GROUP,
    audit_attack_layout, reservation_sizes, validate_attack_reservations,
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_long(bank, address, value):
    struct.pack_into(">I", bank, address - BANK_START, value)


def synthetic_windows():
    normal = bytearray(BANK_SIZE)
    write_long(normal, COLLISION_SITE, COLLISION_BASE)
    for attack in range(NATIVE_AND_SYSTEM_ATTACK_COUNT):
        write_long(normal, COLLISION_BASE + attack * 4, COLLISION_POINTER_END)
    for spec in DIRECTORIES:
        write_long(normal, spec.site, spec.directory)
        for group in range(GROUP_COUNT):
            write_long(normal, spec.directory + group * 4,
                       ATTACK_ROWS_BASE + min(group, SYSTEM_GROUP) * ATTACK_ROW_BYTES
                       + spec.first_row_offset)
    dm = bytearray(normal)
    # A synthetic difference in one system trap record (reaction table only).
    trap_address = ATTACK_ROWS_BASE + SYSTEM_GROUP * ATTACK_ROW_BYTES + 0x10 * 2
    dm[trap_address - BANK_START] = 0x42
    return {selector: bytes(normal if selector == 0 else dm) for selector in COMBAT_WINDOWS}


class AttackGeometryTests(unittest.TestCase):
    def setUp(self):
        self.windows = synthetic_windows()

    def changed_long(self, selector, address, value):
        bank = bytearray(self.windows[selector])
        write_long(bank, address, value)
        return {**self.windows, selector: bytes(bank)}

    def test_exact_native_and_system_geometry(self):
        report = audit_attack_layout(self.windows)
        self.assertEqual(len(report["combat_windows"]), 6)
        self.assertEqual(report["native_groups"], 19)
        self.assertEqual(report["system_group"], 19)
        self.assertEqual(report["trap_ids"], ["0x990", "0x991", "0x992", "0x993"])
        self.assertEqual(report["candidate_groups_not_proven_unused"], list(range(20, 32)))
        self.assertEqual(report["attack_rows_bytes_per_group"], 0x8c0)
        self.assertEqual(report["collision_entries"], 2560)
        self.assertFalse(report["activation_allowed"])
        for bank in report["combat_windows"]:
            self.assertEqual(len(bank["attack_directories"]), 10)
            self.assertEqual(sum(row["row_size"] for row in bank["attack_directories"]), 2240)
            self.assertEqual(bank["collision"]["end_exclusive"], bank["collision"]["first_record"])
            self.assertFalse(bank["collision"]["in_place_extension_allowed"])

    def test_header_pointer_and_native_slot_must_match_pinned_geometry(self):
        for addr in (DIRECTORIES[0].site, DIRECTORIES[2].directory,
                     DIRECTORIES[3].directory + 18 * 4):
            with self.subTest(addr=addr), self.assertRaises(ValueError):
                audit_attack_layout(self.changed_long(4, addr, 0x280000))

    def test_system_and_alias_slots_cannot_be_silently_overridden(self):
        for group in (19, 20, 31):
            with self.subTest(group=group), self.assertRaisesRegex(ValueError, "group pointer"):
                audit_attack_layout(self.changed_long(6, DIRECTORIES[-1].directory + group * 4,
                                                      0x280000))

    def test_collision_pointer_table_and_every_pointer_are_checked(self):
        for addr, value in (
            (COLLISION_SITE, COLLISION_BASE + 2),
            (COLLISION_BASE + 0x9ff * 4, COLLISION_POINTER_END - 2),
            (COLLISION_BASE + 123 * 4, COLLISION_POINTER_END + 1),
            (COLLISION_BASE + 17 * 4, ATTACK_DIRECTORY_BASE),
        ):
            with self.subTest(addr=addr, value=value), self.assertRaises(ValueError):
                audit_attack_layout(self.changed_long(5, addr, value))

    def test_requires_all_six_windows_and_expected_trap_difference(self):
        for windows in (
            {k: v for k, v in self.windows.items() if k != 2},
            {**self.windows, 1: self.windows[0]},
            {**self.windows, 2: self.windows[2][:-1]},
            {**self.windows, 3: bytearray(self.windows[3])},
            {**self.windows, 4: self.windows[0]},
        ):
            with self.assertRaises(ValueError):
                audit_attack_layout(windows)



class ReservationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.windows = synthetic_windows()
        cls.evidence = {label: digest(label.encode()) for label in REQUIRED_EVIDENCE}
        cls.source_hashes = {selector: digest(bank) for selector, bank in cls.windows.items()}

    def reservations(self, group=20):
        reservations = []
        # Synthetic explicitly reserved region; no assertion of free space in
        # any real cartridge is made by this fixture.
        for selector, bank in self.windows.items():
            address = 0x280000
            for site, size in reservation_sizes(group).items():
                reservations.append(AttackRegionReservation(
                    selector, site, address, address + size, self.source_hashes[selector],
                    digest(bank[address - BANK_START:address - BANK_START + size]),
                    digest(b"synthetic independent allocation report"),
                ))
                address += size
        return reservations

    def validate(self, group=20, reservations=None, evidence=None, windows=None):
        return validate_attack_reservations(
            group, self.windows if windows is None else windows,
            self.reservations(group) if reservations is None else reservations,
            self.evidence if evidence is None else evidence,
        )

    def test_group20_size_collision_relocation_and_no_activation(self):
        result = self.validate()
        self.assertEqual(result["proposed_attack_id_range"], ["0xa00", "0xa7f"])
        self.assertEqual(result["attack_rows_bytes_per_window"], 2240)
        self.assertEqual(result["relocated_collision_entries"], 2688)
        self.assertEqual(result["relocated_collision_bytes_per_window"], 10752)
        self.assertEqual(result["preserve_existing_collision_entries"], 2560)
        self.assertEqual(result["reserved_regions"], 66)
        self.assertEqual(len(result["prospective_pointer_updates"]), 66)
        self.assertTrue(result["independent_evidence_referenced_not_verified"])
        self.assertFalse(result["actual_payloads_and_dispatch_qualified"])
        self.assertFalse(result["activation_allowed"])
        self.assertFalse(result["rom_written"])

    def test_native_system_and_out_of_capacity_group_ids_rejected(self):
        for group in (-1, 0, 18, 19, 32, True, 20.0, "20"):
            with self.subTest(group=group), self.assertRaisesRegex(ValueError, "native.*system"):
                reservation_sizes(group)

    def test_higher_group_requires_space_for_intervening_collision_ids(self):
        sizes = reservation_sizes(31)
        self.assertEqual(sizes[COLLISION_SITE], 4096 * 4)
        result = self.validate(group=31)
        self.assertEqual(result["proposed_attack_id_range"], ["0xf80", "0xfff"])
        self.assertEqual(result["relocated_collision_entries"], 4096)
        self.assertFalse(result["activation_allowed"])

    def test_only_selected_group_slots_and_collision_header_are_proposed(self):
        plan = self.validate()["prospective_pointer_updates"]
        for selector in COMBAT_WINDOWS:
            sites = {p["prospective_pointer_site"] for p in plan if p["selector"] == selector}
            self.assertEqual(sites, {hex(COLLISION_SITE), *(hex(d.directory + 20 * 4) for d in DIRECTORIES)})
            for d in DIRECTORIES:
                self.assertNotIn(hex(d.directory + SYSTEM_GROUP * 4), sites)

    def test_missing_duplicate_or_wrong_size_reservation_rejected(self):
        r = self.reservations()
        with self.assertRaisesRegex(ValueError, "coverage"):
            self.validate(reservations=r[:-1])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.validate(reservations=r + [r[0]])
        with self.assertRaisesRegex(ValueError, "size"):
            self.validate(reservations=[replace(r[0], end=r[0].end + 2)] + r[1:])
        with self.assertRaisesRegex(ValueError, "size"):
            self.validate(group=21, reservations=r)

    def test_known_combat_and_collision_data_cannot_be_reserved(self):
        region = self.reservations()[0]
        for start in (BANK_START, COLLISION_BASE, COLLISION_POINTER_END,
                      ATTACK_DIRECTORY_BASE, ATTACK_ROWS_BASE, ATTACK_ROWS_END - 2):
            with self.subTest(start=start), self.assertRaisesRegex(ValueError, "overlaps existing"):
                replace(region, start=start, end=start + 256)

    def test_overlapping_regions_and_stale_preimages_rejected(self):
        r = self.reservations()
        # First two synthetic regions have equal sizes; forcibly overlap them.
        overlap = replace(r[1], start=r[0].start, end=r[0].end)
        with self.assertRaisesRegex(ValueError, "overlapping reservations"):
            self.validate(reservations=[r[0], overlap] + r[2:])
        with self.assertRaisesRegex(ValueError, "source window SHA"):
            self.validate(reservations=[replace(r[0], source_window_sha256="0" * 64)] + r[1:])
        with self.assertRaisesRegex(ValueError, "preimage SHA"):
            self.validate(reservations=[replace(r[0], preimage_sha256="0" * 64)] + r[1:])

    def test_evidence_reference_completeness_does_not_authorize_activation(self):
        for evidence in (
            {}, {key: value for key, value in self.evidence.items() if key != REQUIRED_EVIDENCE[0]},
            {**self.evidence, "unknown": "0" * 64},
        ):
            with self.assertRaisesRegex(ValueError, "complete independent"):
                self.validate(evidence=evidence)
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.validate(evidence={**self.evidence, REQUIRED_EVIDENCE[0]: "garbage"})
        self.assertFalse(self.validate()["activation_allowed"])

    def test_invalid_regions_rejected_even_without_assertions(self):
        r = self.reservations()[0]
        for kw in (dict(selector=1), dict(selector=True), dict(header_site=0x200078),
                   dict(start=r.start + 1), dict(end=r.start), dict(end=BANK_END + 2),
                   dict(allocation_evidence_sha256="bad")):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                replace(r, **kw)

    def test_data_immutable_no_source_or_native_slot_write(self):
        before = {selector: digest(bank) for selector, bank in self.windows.items()}
        self.validate()
        self.assertEqual(before, {selector: digest(bank) for selector, bank in self.windows.items()})


if __name__ == "__main__":
    unittest.main()

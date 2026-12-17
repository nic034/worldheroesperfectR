"""Synthetic resource checks: no copyrighted tiles or actual game data."""
import hashlib
import unittest

from fighter_sprite_contract import (
    BLANK_TILE, C32_LIMIT, C32_RESERVED, RELOCATIONS, TILE_SIZE,
    TilePayload, TileReservation, blank_runs, intersect, subtract,
    survey, validate_sprite_contract,
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


ZERO = bytes(TILE_SIZE)
NONZERO = bytes([0xA5]) * TILE_SIZE
EVIDENCE = sha(b'synthetic ownership report')


class SpriteContractTests(unittest.TestCase):
    def setUp(self):
        self.standard = NONZERO + ZERO * 5 + NONZERO
        self.c32 = NONZERO + ZERO * 3 + NONZERO + ZERO + NONZERO
        self.reservation = TileReservation(1, 4, sha(self.standard), sha(self.c32), EVIDENCE)
        self.tile = TilePayload(2, NONZERO, sha(NONZERO))

    def test_full_alignment_only(self):
        data = b'\x11' + bytes(TILE_SIZE * 3 - 2) + b'\x22'
        self.assertEqual(blank_runs(data), [(1, 2)])
        self.assertEqual(blank_runs(ZERO + NONZERO + ZERO), [(0, 1), (2, 3)])
        self.assertEqual(blank_runs(b''), [])

    def test_invalid_region(self):
        for bad in (b'\0', bytearray(ZERO)):
            with self.assertRaises(ValueError):
                blank_runs(bad)
        with self.assertRaises(ValueError):
            survey(ZERO, ZERO * 2)

    def test_intersection(self):
        self.assertEqual(intersect([(0, 3), (6, 9)], [(1, 7), (8, 10)]),
                         [(1, 3), (6, 7), (8, 9)])
        self.assertEqual(survey(self.standard, self.c32), ([(1, 4), (5, 6)], [(1, 4), (5, 6)]))

    def test_exclusion_removes_all_holes_not_only_nonzero_tiles(self):
        self.assertEqual(subtract([(0, 12)], [(1, 3), (5, 8), (9, 20)]),
                         [(0, 1), (3, 5), (8, 9)])
        self.assertEqual(subtract([(2, 4)], [(1, 5)]), [])
        self.assertEqual(subtract([(0, 1), (4, 5)], [(1, 4)]), [(0, 1), (4, 5)])

    def test_relocation_and_blank_ranges_protected(self):
        self.assertIn((BLANK_TILE, BLANK_TILE + 8), C32_RESERVED)
        for first, last, target in RELOCATIONS:
            self.assertIn((target, target + last - first), C32_RESERVED)
        for first, last in C32_RESERVED:
            for a, b in ((first, first + 1), (last - 1, last), (first - 1, first + 1)):
                with self.assertRaises(ValueError):
                    TileReservation(a, b, EVIDENCE, EVIDENCE, EVIDENCE)

    def test_c32_boundary_and_type(self):
        for a, b in ((-1, 2), (2, 2), (True, 2), (1, C32_LIMIT + 1)):
            with self.assertRaises(ValueError):
                TileReservation(a, b, EVIDENCE, EVIDENCE, EVIDENCE)
        for i in (-1, C32_LIMIT, True):
            with self.assertRaises(ValueError):
                TilePayload(i, ZERO, sha(ZERO))

    def test_payload_fingerprint_size_and_immutability(self):
        for data, digest in ((ZERO[:-1], sha(ZERO[:-1])),
                             (bytearray(ZERO), sha(ZERO)), (ZERO, sha(NONZERO))):
            with self.assertRaises(ValueError):
                TilePayload(2, data, digest)

    def test_complete_references_do_not_activate(self):
        report = validate_sprite_contract(self.standard, self.c32, [self.reservation],
                                          [self.tile], {'idle': [2, 2], 'walk': [2]})
        self.assertEqual(report['distinct_tiles'], 1)
        self.assertEqual(report['frames'], 2)
        self.assertFalse(report['activation_allowed'])
        self.assertFalse(report['ownership_evidence_verified'])

    def test_source_mismatch_fails(self):
        bad = TileReservation(1, 4, EVIDENCE, sha(self.c32), EVIDENCE)
        with self.assertRaisesRegex(ValueError, 'fingerprint'):
            validate_sprite_contract(self.standard, self.c32, [bad], [self.tile], {'idle': [2]})

    def test_reserved_must_be_common_zero(self):
        bad = TileReservation(1, 5, sha(self.standard), sha(self.c32), EVIDENCE)
        with self.assertRaisesRegex(ValueError, 'common zero'):
            validate_sprite_contract(self.standard, self.c32, [bad], [self.tile], {'idle': [2]})

    def test_reject_overlaps_and_duplicate_tiles(self):
        bad = TileReservation(2, 3, sha(self.standard), sha(self.c32), EVIDENCE)
        with self.assertRaisesRegex(ValueError, 'Overlapping'):
            validate_sprite_contract(self.standard, self.c32, [self.reservation, bad],
                                     [self.tile], {'idle': [2]})
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            validate_sprite_contract(self.standard, self.c32, [self.reservation],
                                     [self.tile, self.tile], {'idle': [2]})

    def test_reject_missing_ownership(self):
        with self.assertRaisesRegex(ValueError, 'no explicit reservation'):
            validate_sprite_contract(self.standard, self.c32, [], [self.tile], {'idle': [2]})
        with self.assertRaises(ValueError):
            TileReservation(1, 4, sha(self.standard), sha(self.c32), '')

    def test_reject_invalid_reference(self):
        for frame in ({'idle': [3]}, {'idle': [True]}, {}, {'idle': []}):
            with self.assertRaises(ValueError):
                validate_sprite_contract(self.standard, self.c32, [self.reservation],
                                         [self.tile], frame)

    def test_authored_atlas_end_to_end(self):
        # The independent authoring utility emits logical tiles and explicit
        # transparent cells. Assign an audited synthetic range, never ROM art.
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'art'))
        try:
            from fighter_tiles import compile_frames
            atlas = compile_frames({'idle': [[5] * 16 for _ in range(16)],
                                    'blank': [[0] * 16 for _ in range(16)]})
        finally:
            sys.path.pop(0)
        data = atlas.tiles[0]
        report = validate_sprite_contract(
            self.standard, self.c32, [self.reservation],
            [TilePayload(2, data, sha(data))], atlas.references([2]))
        self.assertEqual(report['frames'], 2)
        self.assertEqual(report['distinct_tiles'], 1)
        self.assertFalse(report['activation_allowed'])

    def test_unreferenced_payload_rejected(self):
        second = TilePayload(3, NONZERO, sha(NONZERO))
        with self.assertRaisesRegex(ValueError, 'Unreferenced'):
            validate_sprite_contract(self.standard, self.c32, [self.reservation],
                                     [self.tile, second], {'idle': [2]})


if __name__ == '__main__':
    unittest.main()

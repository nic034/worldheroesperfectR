#!/usr/bin/env python3
"""Compare differential title algorithm with original tile/attribute specification.
This is a mathematical model, not an execution of title.s.
"""
import unittest


def reference(age):
    phase = (age & 127) // 3 * 2 - 14
    result = []
    for c in range(20):
        for r in range(14):
            off = phase - 2*c + ((13-r) & 14)
            tile = 0x8000 if age < 128 and off < 0 else 0x8000+c*14+r
            attr = 0xf810 if 2 <= off <= 6 else 0xf910 if 0 <= off <= 10 else 0xfa10
            result.append((tile, attr))
    return result


def update(state, age, initialize=False):
    if initialize:
        state[:] = [(0x8000, 0xfa10)] * 280
        return 560
    if not (age & 127) or (age & 127) % 3:
        return 0
    phase = (age & 127) // 3 * 2 - 14
    count = 0
    for c in range(20):
        for r in range(0, 14, 2):
            offset = phase - 2*c + 12-r
            if offset not in (0, 2, 8, 12):
                continue
            attr = {0:0xf910, 2:0xf810, 8:0xf910, 12:0xfa10}[offset]
            for rr in (r, r+1):
                i = c*14+rr
                state[i] = (0x8000+i, attr)
                count += 2
    return count


class TitleDeltaTest(unittest.TestCase):
    def test_reference_equivalence(self):
        for initial in (0x1234, 0xffff):
            state = [(initial, initial)] * 280
            writes = []
            for frame in range(1024):
                age = frame if frame < 256 else 128 + (frame-256) % 128
                writes.append(update(state, age, frame == 0))
                self.assertEqual(state, reference(age), f'frame {frame}, age {age}')
            self.assertEqual(max(writes[1:]), 112)
            self.assertEqual(writes[1:].count(0), 767)

    def test_reentry_at_every_age(self):
        state = [(0, 0)] * 280
        for age in range(256):
            state[:] = reference(age)
            update(state, 0, True)
            self.assertEqual(state, reference(0))

    def test_wrap_and_static_phases(self):
        self.assertEqual(reference(127), reference(128))
        self.assertEqual(reference(255), reference(128))
        for age in (1, 2, 4, 5, 129, 130, 254, 255):
            self.assertEqual(reference(age), reference(age-1))


if __name__ == '__main__':
    unittest.main()

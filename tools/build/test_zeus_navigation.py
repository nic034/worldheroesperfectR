"""ROM-free regression for the two-entry Zeus cursor route."""
import unittest
from roster import apply_zeus_navigation, SELECTOR_DIRECTIONS, HANZOU, ZEUS


class ZeusNavigationTests(unittest.TestCase):
    def fixture(self):
        # Synthetic contents. Only the two exact expected previous route
        # bytes are required; all other offsets must survive unchanged.
        program = bytearray(b'\x5a' * 0x20000)
        program[SELECTOR_DIRECTIONS[1] + HANZOU] = 1
        program[SELECTOR_DIRECTIONS[0] + ZEUS] = 7
        program[SELECTOR_DIRECTIONS[1] + 7] = ZEUS
        program[SELECTOR_DIRECTIONS[0] + HANZOU] = 1
        return program

    def test_exact_two_byte_diff(self):
        p = self.fixture()
        before = p[:]
        apply_zeus_navigation(p)
        changes = {i: (a, b) for i, (a, b) in enumerate(zip(before, p)) if a != b}
        self.assertEqual(changes, {
            SELECTOR_DIRECTIONS[1] + HANZOU: (1, ZEUS),
            SELECTOR_DIRECTIONS[0] + ZEUS: (7, HANZOU),
        })
        self.assertEqual(p[SELECTOR_DIRECTIONS[1] + 7], ZEUS)
        self.assertEqual(p[SELECTOR_DIRECTIONS[0] + HANZOU], 1)

    def test_wrong_signature_is_atomic(self):
        for addr in [SELECTOR_DIRECTIONS[0] + ZEUS, SELECTOR_DIRECTIONS[1] + HANZOU]:
            p = self.fixture()
            p[addr] = 0xff
            before = p[:]
            with self.assertRaises(ValueError):
                apply_zeus_navigation(p)
            self.assertEqual(p, before)


if __name__ == '__main__':
    unittest.main()

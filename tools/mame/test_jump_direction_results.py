"""Pure result checks for the real-controller jump regression."""

import unittest
from test_jump_direction import read_jump


def trace(direction='forward', trajectory=1, camera_shift=False, pattern='direct', matched=True):
    bits = {'up': 1, 'forward': 9, 'back': 5}[direction]
    result = []
    for t in range(71):
        rise = min(max(t-7, 0), max(55-t, 0))*600
        # All positions can be scrolled together by the camera.
        scroll = -512 if camera_shift and t == 70 else 0
        dx = trajectory*rise//3
        result.append(dict(trial='1', repeat='1', direction=direction, pattern=pattern, facing='right', hold='6',
                           mask=str(15 ^ bits), phase='held' if 1 <= t <= 6 else 'released', t=str(t),
                           x=str((0x6400+dx+scroll)&65535), other_x=str((0xbc00+scroll)&65535),
                           y=str((0x4800+rise+scroll)&65535), other_y=str((0x4800+scroll)&65535),
                           state=str(17 if 0 < t < 56 else 4), life='192', other_life='192', delay='0',
                           reads=str(int(1 <= t <= 6)), matched=str(int(matched and 1 <= t <= 6)),
                           input=str(bits if matched and 1 <= t <= 6 else 0)))
    return result


def timer(value=0):
    return [dict(pc=str(0x2d2ae), new=str(value))]


class JumpResultTests(unittest.TestCase):
    def test_correct_direction_and_camera_motion(self):
        result = read_jump(trace(camera_shift=True), timer())
        self.assertEqual(result['status'], 'PASS', result)
        self.assertEqual(result['outcome'], 'airborne')

    def test_wrong_direction_rejected(self):
        result = read_jump(trace(trajectory=-1), timer())
        self.assertEqual(result['status'], 'FAIL')
        self.assertIn('diagonal jump failed to travel in commanded direction', result['errors'])

    def test_missing_game_input_rejected(self):
        result = read_jump(trace(matched=False), timer())
        self.assertEqual(result['status'], 'FAIL')
        self.assertEqual(result['game_input_matches'], 0)

    def test_corrupt_timer_rejected_even_if_jump_launches(self):
        result = read_jump(trace(), timer(60))
        self.assertEqual(result['status'], 'FAIL')
        self.assertEqual(result['delay_init_nonzero'], 1)

    def test_timer_instrumentation_required(self):
        result = read_jump(trace(), [])
        self.assertEqual(result['status'], 'FAIL')
        self.assertEqual(result['delay_init_writes'], 0)


if __name__ == '__main__':
    unittest.main()

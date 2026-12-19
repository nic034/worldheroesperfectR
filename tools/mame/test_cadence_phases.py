#!/usr/bin/env python3
"""Exercise strict reconciliation of the phase trace with frame cadence."""
import csv
import tempfile
import unittest
from pathlib import Path

from cadence_phases import analyze


class PhaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.cadence = Path(self.temp.name) / 'cadence.csv'
        self.phases = Path(self.temp.name) / 'phases.csv'
        self.rows = [
            [1, 100, 1, 'eaca', 1000, 900, 1, 1, '104', 'c8'],
            [1, 101, 0, 'eace', 1000, -1, 1, 1, 'c8', 'c8'],
            [1, 102, 1, 'eaca', 1000, 50, 0, 1, 'c8', 'c8'],
        ]
        self.events = [
            [1, 100, 100, 'raster_ack', '10ea80', 'bc92', 1],
            [1, 100, 130, 'floor_write', '2f2c0', '0', 1],
            [1, 100, 200, 'video_ack', '9250', 'eaca', 0],
            [1, 100, 900, 'update', 'e7b2', '0', 0],
            [1, 101, 200, 'video_ack', '9250', 'eace', 0],
            [1, 101, 990, 'raster_ack', '10ea80', 'be1c', 2],
            [1, 102, 20, 'floor_write', '2f2c0', '0', 2],
            [1, 102, 50, 'update', 'e7b2', '0', 0],
            [1, 102, 200, 'video_ack', '9250', 'eaca', 0],
        ]

    def run_trace(self):
        for path, header, rows in (
            (self.cadence, 'segment,frame,updates,interrupted_pc,period_cycles,update_offset_cycles,'
                           'raster_irqs,video_irqs,state,opponent_state', self.rows),
            (self.phases, 'segment,frame,cycle,event,pc,interrupted_pc,irq_id', self.events),
        ):
            with path.open('w', newline='') as stream:
                writer = csv.writer(stream)
                writer.writerow(header.split(','))
                writer.writerows(rows)
        return analyze(self.cadence, self.phases)

    def test_cross_frame_write_and_update_gap(self):
        result = self.run_trace()
        self.assertEqual(result['max_update_interval_cycles'], 1150)
        self.assertEqual(result['missed_state_pairs'], {'c8/c8': 1})
        self.assertEqual(result['updated']['floor_writes'], 2)
        self.assertEqual(result['updated']['median_partial_irq_cycles_per_frame'], 30)
        self.assertEqual(result['missed']['floor_writes'], 0)
        self.assertEqual(result['missed_ack_frame_to_floor_write_top10_by_cycles'],
                         [{'pc': 'be1c', 'writes': 1, 'cycles_sum': 30,
                           'median_cycles': 30, 'max_cycles': 30}])

    def test_missing_ack(self):
        del self.events[5]
        with self.assertRaisesRegex(ValueError, 'disagrees'):
            self.run_trace()

    def test_duplicate_floor(self):
        self.events.insert(2, self.events[1])
        with self.assertRaisesRegex(ValueError, 'unique preceding'):
            self.run_trace()

    def test_wrong_irq_id(self):
        self.events[6][-1] = 1
        with self.assertRaisesRegex(ValueError, 'unique preceding'):
            self.run_trace()

    def test_mismatched_offset(self):
        self.events[3][2] = 901
        with self.assertRaisesRegex(ValueError, 'update offset'):
            self.run_trace()

    def test_outside_frame(self):
        self.events[3][2] = 1001
        with self.assertRaisesRegex(ValueError, 'outside'):
            self.run_trace()

    def test_unknown_frame(self):
        self.events.append([1, 103, 1, 'update', 'e7b2', '0', 0])
        with self.assertRaisesRegex(ValueError, 'outside sampled'):
            self.run_trace()

    def test_wrong_video_pc(self):
        self.events[4][5] = 'ffff'
        with self.assertRaisesRegex(ValueError, 'interrupted PC'):
            self.run_trace()

    def test_wrong_update_pc(self):
        self.events[3][4] = 'ffff'
        with self.assertRaisesRegex(ValueError, 'native update marker'):
            self.run_trace()

    def test_wrong_video_marker(self):
        self.events[2][4] = 'ffff'
        with self.assertRaisesRegex(ValueError, 'VBlank acknowledgement'):
            self.run_trace()

    def test_segment_boundary_rejects_stale_irq(self):
        self.rows[2][0] = 2
        for event in self.events[6:]:
            event[0] = 2
        with self.assertRaisesRegex(ValueError, 'unique preceding'):
            self.run_trace()


if __name__ == '__main__':
    unittest.main()
